import { common, wantAgent, WantAgent } from '@kit.AbilityKit';
import { backgroundTaskManager } from '@kit.BackgroundTasksKit';
import { runningLock } from '@kit.BasicServicesKit';
import { notificationManager } from '@kit.NotificationKit';
import { fileIo } from '@kit.CoreFileKit';
import { util } from '@kit.ArkTS';
import { hilog } from '@kit.PerformanceAnalysisKit';

type CancelHandler = (info: backgroundTaskManager.ContinuousTaskCancelInfo) => void;
type SuspendHandler = (info: backgroundTaskManager.ContinuousTaskSuspendInfo) => void;
type ActiveHandler = (info: backgroundTaskManager.ContinuousTaskActiveInfo) => void;

/**
 * Keeps the local Harness process alive while the app is in the background.
 *
 * HarmonyOS has no arbitrary "specialUse" foreground service for normal apps.
 * The closest capability is a continuous task; this uses the dataTransfer mode
 * (available to normal apps with KEEP_BACKGROUND_RUNNING) and records a
 * heartbeat so background execution can be verified on device.
 */
export class BackgroundKeeper {
  private started: boolean = false;
  private refreshTimer: number = -1;
  private heartbeatTimer: number = -1;
  private retryTimer: number = -1;
  private userStopped: boolean = false;
  // The platform start/stop calls and permission prompt can span several UI events.
  private transition: Promise<void> = Promise.resolve();
  private cancelHandler?: CancelHandler;
  private suspendHandler?: SuspendHandler;
  private activeHandler?: ActiveHandler;
  private powerLock?: runningLock.RunningLock;
  private notificationId: number = 1001;
  private suspended: boolean = false;
  private cancelled: boolean = false;
  private retried: boolean = false;
  private generation: number = 0;
  private changed?: (userCancelled: boolean) => void;

  observe(listener: (userCancelled: boolean) => void): void {
    this.changed = listener;
  }

  isActive(): boolean {
    return this.started && !this.userStopped && !this.cancelled && !this.suspended;
  }

  isSuspended(): boolean {
    return this.started && !this.cancelled && this.suspended;
  }

  start(context: common.UIAbilityContext): Promise<boolean> {
    this.userStopped = false;
    this.retried = false;
    return this.enqueueStart(context);
  }

  private enqueueStart(context: common.UIAbilityContext): Promise<boolean> {
    const start = this.transition.then(() => this.begin(context));
    this.transition = start.then(() => {});
    return start;
  }

  private async begin(context: common.UIAbilityContext): Promise<boolean> {
    if (this.userStopped) return false;
    if (this.started) return this.isActive();
    this.suspended = false;
    this.cancelled = false;
    try {
      const info: wantAgent.WantAgentInfo = {
        wants: [{ bundleName: context.abilityInfo.bundleName, abilityName: context.abilityInfo.name }],
        actionType: wantAgent.OperationType.START_ABILITY,
        requestCode: 0,
      };
      const agent: WantAgent = await wantAgent.getWantAgent(info);
      if (this.userStopped) return false;
      await backgroundTaskManager.startBackgroundRunning(
        context, backgroundTaskManager.BackgroundMode.DATA_TRANSFER, agent);
      this.started = true;
      if (this.userStopped) return false;
      this.registerEvents(context);
      this.changed?.(false);
      await this.acquirePowerLock();
      if (this.userStopped || this.cancelled) return false;
      this.startHeartbeat(context);
      await this.publishNotification(context);
      if (this.userStopped || this.cancelled) return false;
      this.refreshTimer = setInterval(() => { this.refresh(context); }, 60000);
      hilog.info(0xD005, 'DSHClient', 'background continuous task started');
      return true;
    } catch (error) {
      await this.release(context, true);
      hilog.warn(0xD005, 'DSHClient', 'background continuous task unavailable: %{public}s', String(error));
      return false;
    }
  }

  stop(context: common.UIAbilityContext): Promise<void> {
    this.userStopped = true;
    if (this.retryTimer >= 0) {
      clearTimeout(this.retryTimer);
      this.retryTimer = -1;
    }
    this.transition = this.transition.then(() => this.release(context, true));
    return this.transition;
  }

  private async release(context: common.UIAbilityContext, stopTask: boolean): Promise<void> {
    if (!this.started) return;
    this.started = false;
    this.generation++;
    this.changed?.(false);
    this.unregisterEvents();
    if (this.refreshTimer >= 0) {
      clearInterval(this.refreshTimer);
      this.refreshTimer = -1;
    }
    if (this.heartbeatTimer >= 0) {
      clearInterval(this.heartbeatTimer);
      this.heartbeatTimer = -1;
    }
    try {
      await this.releasePowerLock();
      try { await notificationManager.cancel(this.notificationId); } catch (error) { /* optional */ }
      if (stopTask) await backgroundTaskManager.stopBackgroundRunning(context);
    } catch (error) {
      hilog.warn(0xD005, 'DSHClient', 'background continuous task stop failed: %{public}s', String(error));
    }
  }

  private async publishNotification(context: common.UIAbilityContext): Promise<void> {
    try {
      if (!notificationManager.isNotificationEnabledSync()) {
        await notificationManager.requestEnableNotification(context);
      }
      const stopAgent: WantAgent = await wantAgent.getWantAgent({
        wants: [{
          bundleName: context.abilityInfo.bundleName,
          abilityName: context.abilityInfo.name,
          parameters: { stopBackground: true },
        }],
        actionType: wantAgent.OperationType.START_ABILITY,
        requestCode: 1,
      });
      const request: notificationManager.NotificationRequest = {
        id: this.notificationId,
        notificationSlotType: notificationManager.SlotType.SERVICE_INFORMATION,
        isOngoing: true,
        content: {
          notificationContentType: notificationManager.ContentType.NOTIFICATION_CONTENT_BASIC_TEXT,
          normal: {
            title: 'DeepSeek Harness',
            text: '正在后台运行，点击按钮停止后台常驻',
          },
        },
        actionButtons: [{ title: '停止后台', wantAgent: stopAgent }],
      };
      await notificationManager.publish(request);
      hilog.info(0xD005, 'DSHClient', 'background notification published');
    } catch (error) {
      hilog.warn(0xD005, 'DSHClient', 'background notification unavailable: %{public}s', String(error));
    }
  }

  private async acquirePowerLock(): Promise<void> {
    try {
      if (!runningLock.isSupported(runningLock.RunningLockType.BACKGROUND_USER_IDLE)) {
        hilog.warn(0xD005, 'DSHClient', 'background running lock not supported');
        return;
      }
      this.powerLock = await runningLock.create('dsh-background-runtime',
        runningLock.RunningLockType.BACKGROUND_USER_IDLE);
      this.powerLock.hold(-1);
      hilog.info(0xD005, 'DSHClient', 'background running lock acquired');
    } catch (error) {
      hilog.warn(0xD005, 'DSHClient', 'background running lock unavailable: %{public}s', String(error));
    }
  }

  private async releasePowerLock(): Promise<void> {
    try {
      this.powerLock?.unhold();
    } catch (error) {
      hilog.warn(0xD005, 'DSHClient', 'background running lock release failed');
    }
    this.powerLock = undefined;
  }

  private refresh(context: common.UIAbilityContext): void {
    if (!this.isActive()) return;
    backgroundTaskManager.updateBackgroundRunning(context, ['dataTransfer']).catch((error: Error) => {
      hilog.warn(0xD005, 'DSHClient', 'background task refresh failed: %{public}s', String(error));
    });
  }

  private registerEvents(context: common.UIAbilityContext): void {
    const generation = ++this.generation;
    this.cancelHandler = (info) => {
      if (this.generation !== generation || this.cancelled || this.userStopped) return;
      this.cancelled = true;
      hilog.warn(0xD005, 'DSHClient', 'background task cancelled reason=%{public}d detail=%{public}d',
        info.reason, info.detailedReason ?? -1);
      const userCancelled = info.reason === backgroundTaskManager.ContinuousTaskCancelReason.USER_CANCEL ||
        info.reason === backgroundTaskManager.ContinuousTaskCancelReason.USER_CANCEL_REMOVE_NOTIFICATION ||
        info.detailedReason === backgroundTaskManager.ContinuousTaskDetailedCancelReason.USER_CANCEL_REMOVE_NOTIFICATION;
      // A policy rejection or an explicit stop must never start a retry loop.
      this.transition = this.transition.then(() => this.release(context, false));
      this.changed?.(userCancelled);
      if (!userCancelled && !this.retried && info.detailedReason === undefined &&
        info.reason === backgroundTaskManager.ContinuousTaskCancelReason.SYSTEM_CANCEL) {
        this.scheduleRetry(context);
      }
    };
    this.suspendHandler = (info) => {
      if (this.generation !== generation || this.cancelled || this.userStopped) return;
      this.suspended = true;
      this.changed?.(false);
      hilog.warn(0xD005, 'DSHClient', 'background task suspended reason=%{public}d', info.suspendReason);
    };
    this.activeHandler = () => {
      if (this.generation !== generation || this.cancelled || this.userStopped) return;
      this.suspended = false;
      this.changed?.(false);
      hilog.info(0xD005, 'DSHClient', 'background task active');
    };
    backgroundTaskManager.on('continuousTaskCancel', this.cancelHandler);
    backgroundTaskManager.on('continuousTaskSuspend', this.suspendHandler);
    backgroundTaskManager.on('continuousTaskActive', this.activeHandler);
  }

  private unregisterEvents(): void {
    if (this.cancelHandler) backgroundTaskManager.off('continuousTaskCancel', this.cancelHandler);
    if (this.suspendHandler) backgroundTaskManager.off('continuousTaskSuspend', this.suspendHandler);
    if (this.activeHandler) backgroundTaskManager.off('continuousTaskActive', this.activeHandler);
    this.cancelHandler = undefined;
    this.suspendHandler = undefined;
    this.activeHandler = undefined;
  }

  private scheduleRetry(context: common.UIAbilityContext): void {
    if (this.retryTimer >= 0 || this.userStopped || !this.started) return;
    this.retried = true;
    this.retryTimer = setTimeout(() => {
      this.retryTimer = -1;
      if (this.userStopped) return;
      hilog.info(0xD005, 'DSHClient', 'background task retry');
      void this.enqueueStart(context);
    }, 3000);
  }

  private startHeartbeat(context: common.UIAbilityContext): void {
    const write = () => {
      if (!this.isActive()) return;
      try {
        const path = context.filesDir + '/background-heartbeat.json';
        const body = JSON.stringify({ at: Date.now(), pid: 0 }) + '\n';
        const file = fileIo.openSync(path,
          fileIo.OpenMode.WRITE_ONLY | fileIo.OpenMode.CREATE | fileIo.OpenMode.TRUNC);
        const payload = new util.TextEncoder().encodeInto(body);
        try { fileIo.writeSync(file.fd, payload.buffer as ArrayBuffer); } finally { fileIo.closeSync(file); }
      } catch (error) {
        hilog.warn(0xD005, 'DSHClient', 'background heartbeat failed');
      }
    };
    write();
    this.heartbeatTimer = setInterval(write, 5000);
  }
}

export const backgroundKeeper = new BackgroundKeeper();
