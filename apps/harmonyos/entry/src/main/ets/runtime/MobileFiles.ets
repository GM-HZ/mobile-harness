import { common, Want } from '@kit.AbilityKit';
import { UIContext } from '@kit.ArkUI';
import { fileIo as fs, fileUri, picker } from '@kit.CoreFileKit';
import { photoAccessHelper } from '@kit.MediaLibraryKit';
import { webview } from '@kit.ArkWeb';
import { systemShare } from '@kit.ShareKit';
import { uniformTypeDescriptor } from '@kit.ArkData';
import { util } from '@kit.ArkTS';
import { hasPrivacyConsent, isAppGalleryBuild, readAppGalleryLink } from './PrivacyConsent';

const MAX_FILES = 9;
const MAX_EXPORT = 128 * 1024 * 1024;
const BLUE = '#1559C8';
let pending: string[] = [];
let generation = 0;

function providerFile(uri: string): boolean {
  // Never turn an incoming Want into a path or grant access to our own sandbox.
  if (!/^file:\/\/(docs|media)\//.test(uri) || uri.length > 4096) return false;
  try {
    const path = decodeURIComponent(uri);
    return !/[\\\x00-\x1F]/.test(path) && !path.split('/').includes('..') && !/%[0-9a-f]{2}/i.test(path);
  } catch (_) { return false; }
}

export async function receiveFiles(context: common.UIAbilityContext, want: Want): Promise<void> {
  if (want.action !== 'ohos.want.action.sendData' && want.action !== 'ohos.want.action.sendMultipleData') return;
  if (isAppGalleryBuild(context) && !hasPrivacyConsent(context, readAppGalleryLink(context, 'appgallery-privacy-url'))) return;
  const current = ++generation;
  pending = [];
  try {
    const records = (await systemShare.getSharedData(want)).getRecords();
    if (generation !== current) return;
    const files: string[] = [];
    for (const record of records) {
      if (record.uri && providerFile(record.uri) && !files.includes(record.uri)) files.push(record.uri);
    }
    const prompt = context.windowStage.getMainWindowSync().getUIContext().getPromptAction();
    if (!files.length || files.length > MAX_FILES) {
      prompt.showToast({ message: '请从相册或文件管理分享 1 至 9 个文件' });
      return;
    }
    pending = files;
    prompt.showToast({ message: '已收到分享，请在目标对话点「+」添加附件' });
    setTimeout(() => { if (generation === current) pending = []; }, 300000);
  } catch (_) { /* A missing or expired provider grant is never a filesystem fallback. */ }
}

async function chooseFiles(ui: UIContext): Promise<string[]> {
  const context = ui.getHostContext() as common.UIAbilityContext;
  const files = pending;
  const prompt = ui.getPromptAction();
  const choice = files.length
    ? await prompt.showActionMenu({ title:'添加附件', buttons:[
        { text:'从相册选择', color:BLUE }, { text:'选择文件', color:BLUE },
        { text:'添加刚分享的 ' + files.length + ' 个文件', color:BLUE }] })
    : await prompt.showActionMenu({ title:'添加附件', buttons:[
        { text:'从相册选择', color:BLUE }, { text:'选择文件', color:BLUE }] });
  if (choice.index === 2 && files === pending) {
    const names = files.map((uri: string) => {
      const resource = uri.split('?')[0];
      return leaf(decodeURIComponent(resource.slice(resource.lastIndexOf('/') + 1)));
    });
    const confirm = await prompt.showDialog({ title:'加入当前对话？', message:names.join('\n'),
      buttons:[{ text:'取消', color:BLUE }, { text:'添加附件', color:BLUE }] });
    if (files !== pending) return [];
    pending = [];
    return confirm.index === 1 ? files : [];
  }
  if (choice.index === 0) {
    const result = await new photoAccessHelper.PhotoViewPicker().select({
      MIMEType: photoAccessHelper.PhotoViewMIMETypes.IMAGE_TYPE, maxSelectNumber:MAX_FILES
    });
    return result.photoUris;
  }
  if (choice.index === 1) return new picker.DocumentViewPicker(context).select({ maxSelectNumber:MAX_FILES });
  return [];
}

export async function pickComposerFiles(ui: UIContext, result: FileSelectorResult,
  allowed: () => boolean): Promise<void> {
  let files: string[] = [];
  try {
    files = await chooseFiles(ui);
  } catch (_) { /* User cancelled. */ }
  try {
    result.handleFileList(allowed() ? files : []);
  } catch (_) { /* Renderer was replaced while the picker was open. */ }
}

function leaf(suggested: string): string {
  const clean = suggested.replace(/[\\/:*?"<>|\x00-\x1F\x7F\u202A-\u202E\u2066-\u2069]/g, '_').trim();
  return clean && clean !== '.' && clean !== '..' && clean.length <= 80 ? clean : 'DSH-download';
}

async function sweepExports(base: string): Promise<void> {
  try {
    for (const entry of await fs.listFile(base)) {
      if (!/^[a-f0-9-]{36}$/i.test(entry)) continue;
      const dir = base + '/' + entry;
      const stat = await fs.stat(dir);
      if (stat.isDirectory() && Date.now() - stat.mtime * 1000 > 86400000) await fs.rmdir(dir);
    }
  } catch (_) { /* Cache might already be evicted. */ }
}

async function exportFile(ui: UIContext, path: string, name: string, allowed: () => boolean): Promise<void> {
  const context = ui.getHostContext() as common.UIAbilityContext;
  const prompt = ui.getPromptAction();
  let shared = false;
  try {
    const stat = await fs.stat(path);
    if (!allowed() || !stat.isFile() || stat.size > MAX_EXPORT) return;
    const choice = await prompt.showActionMenu({ title:name,
      buttons:[{ text:'保存到文件', color:BLUE }, { text:'系统分享', color:BLUE }] });
    if (!allowed()) return;
    if (choice.index === 0) {
      const targets = await new picker.DocumentViewPicker(context).save({ newFileNames:[name] });
      if (!targets.length || !allowed()) return;
      const file = await fs.open(targets[0], fs.OpenMode.WRITE_ONLY | fs.OpenMode.TRUNC);
      try { await fs.copyFile(path, file.fd); } finally { await fs.close(file); }
      prompt.showToast({ message:'文件已保存' });
    } else if (choice.index === 1) {
      const extension = name.lastIndexOf('.') > 0 ? name.slice(name.lastIndexOf('.')) : '';
      const type = extension ? uniformTypeDescriptor.getUniformDataTypeByFilenameExtension(extension) : 'general.file';
      const data = new systemShare.SharedData({ utd:type || 'general.file', uri:fileUri.getUriFromPath(path) });
      await new systemShare.ShareController(data).show(context, {});
      shared = true; // Recipients may open the grant after the sheet closes.
    }
  } catch (err) {
    if ((err as Error).message?.toLowerCase().includes('cancel') !== true) {
      prompt.showToast({ message:'文件未导出，请重试' });
    }
  } finally {
    if (!shared) await fs.rmdir(path.slice(0, path.lastIndexOf('/'))).catch(() => {});
  }
}

// Only a completed local blob can be exported. The Web client never chooses a sandbox path.
export function attachExports(view: webview.WebviewController, ui: UIContext,
  origin: string, allowed: () => boolean): void {
  const delegate = new webview.WebDownloadDelegate();
  const base = (ui.getHostContext() as common.UIAbilityContext).cacheDir + '/mh-exports';
  const paths = new Map<string, string>();
  void sweepExports(base);
  delegate.onBeforeDownload((item: webview.WebDownloadItem) => {
    if (!allowed() || !item.getUrl().startsWith('blob:' + origin + '/') || paths.size) {
      item.cancel();
      return;
    }
    if (item.getTotalBytes() > MAX_EXPORT) {
      item.cancel();
      ui.getPromptAction().showToast({ message:'导出文件不能超过 128 MiB' });
      return;
    }
    try {
      const dir = base + '/' + util.generateRandomUUID();
      fs.mkdirSync(dir, true);
      const path = dir + '/' + leaf(item.getSuggestedFileName());
      paths.set(item.getGuid(), path);
      item.start(path);
    } catch (_) {
      paths.delete(item.getGuid());
      item.cancel();
    }
  });
  delegate.onDownloadUpdated((item: webview.WebDownloadItem) => {
    if (!allowed()) item.cancel();
    else if (item.getReceivedBytes() > MAX_EXPORT) {
      item.cancel();
      ui.getPromptAction().showToast({ message:'导出文件不能超过 128 MiB' });
    }
  });
  delegate.onDownloadFailed((item: webview.WebDownloadItem) => {
    const path = paths.get(item.getGuid());
    paths.delete(item.getGuid());
    if (path) void fs.rmdir(path.slice(0, path.lastIndexOf('/'))).catch(() => {});
  });
  delegate.onDownloadFinish((item: webview.WebDownloadItem) => {
    const path = paths.get(item.getGuid());
    paths.delete(item.getGuid());
    if (path && path === item.getFullPath()) void exportFile(ui, path, path.slice(path.lastIndexOf('/') + 1), allowed);
  });
  view.setDownloadDelegate(delegate);
}
