import { common } from '@kit.AbilityKit';
import { util } from '@kit.ArkTS';
import { webview } from '@kit.ArkWeb';
import { fileIo } from '@kit.CoreFileKit';

interface OfficeBuild {
  selfBuild: boolean;
  officeDelivery: string;
}

export function officeOnDemand(context: common.UIAbilityContext): boolean {
  try {
    const raw = context.resourceManager.getRawFileContentSync('dsh-self-build.json');
    const config = JSON.parse(util.TextDecoder.create('utf-8').decodeToString(raw)) as OfficeBuild;
    return config.selfBuild && config.officeDelivery === 'on-demand';
  } catch (_) {
    return false;
  }
}

// No Web instance until a local Office job has a live, private loopback origin.
@Component
struct OfficeFrame {
  address: string = '';
  onExit: () => void = () => {};
  private view: webview.WebviewController = new webview.WebviewController();

  build() {
    Web({ src: this.address, controller: this.view, incognitoMode: true })
      .fileAccess(false).javaScriptAccess(true).width(2).height(2).opacity(0)
      .onTitleReceive((event) => {
        if (event?.title === 'office-closed') this.onExit();
      })
      .onRenderExited(() => { this.onExit(); })
      .onErrorReceive((event) => {
        if (event?.request.isMainFrame()) this.onExit();
      })
      .onLoadIntercept((event) => {
        return !event || (event.data.isMainFrame() && event.data.getRequestUrl() !== this.address);
      })
  }
}

@Component
export struct OfficeViews {
  @State private views: string[] = [];
  private watcher?: fileIo.Watcher;
  private dir: string = '';
  private tickets: Map<string, string> = new Map();

  aboutToAppear(): void {
    this.dir = (this.getUIContext().getHostContext() as common.UIAbilityContext).filesDir + '/mh-office';
    try {
      if (!fileIo.accessSync(this.dir)) fileIo.mkdirSync(this.dir);
      // IN_MOVED_TO publishes the complete ticket, IN_DELETE releases the frame.
      this.watcher = fileIo.createWatcher(this.dir, 0x80 | 0x200, () => { this.refresh(); });
      this.watcher.start();
      this.refresh();
    } catch (_) {
      // A missing consumer times out the probe before any assets are fetched.
    }
  }

  aboutToDisappear(): void {
    this.watcher?.stop();
    this.views = [];
  }

  private release(address: string): void {
    const ticket = this.tickets.get(address);
    if (!ticket) return;
    try {
      if (fileIo.readTextSync(ticket) === address) fileIo.unlinkSync(ticket);
    } catch (_) {
      // Normal completion removes the ticket in the broker.
    }
  }

  private refresh(): void {
    this.tickets.clear();
    const active: string[] = [];
    for (const name of fileIo.listFileSync(this.dir)) {
      const file = this.dir + '/' + name;
      try {
        if (name === 'download') {
          fileIo.unlinkSync(file);
          this.getUIContext().getPromptAction().showToast({ message: '正在下载 Office 转换组件（约 46 MiB），完成后可离线复用' });
        } else if (/^[a-f0-9-]{36}\.web$/.test(name) && active.length < 8) {
          const address = fileIo.readTextSync(file);
          if (/^http:\/\/127\.0\.0\.1:[1-9][0-9]{3,4}\/[a-f0-9-]{36}\/$/.test(address)) {
            active.push(address);
            this.tickets.set(address, file);
          }
        }
      } catch (_) {
        // The job may have completed after listFileSync.
      }
    }
    this.views = active;
  }

  build() {
    Stack() {
      ForEach(this.views, (address: string) => {
        OfficeFrame({ address: address, onExit: () => { this.release(address); } })
      }, (address: string) => address)
    }.width(2).height(2).hitTestBehavior(HitTestMode.None)
  }
}
