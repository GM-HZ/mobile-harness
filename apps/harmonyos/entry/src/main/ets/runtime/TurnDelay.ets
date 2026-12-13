import { backgroundTaskManager } from '@kit.BackgroundTasksKit';
import { hilog } from '@kit.PerformanceAnalysisKit';

// One short grant for an existing turn. Never start or change the opt-in keeper.
export class TurnDelay {
  private request: number = -1;
  private poll: number = -1;
  private deadline: number = -1;
  private generation: number = 0;

  enter(active: () => boolean): void {
    if (this.request >= 0 || !active()) return;
    const generation = ++this.generation;
    const release = (): void => {
      if (generation === this.generation) this.leave();
    };
    try {
      const grant = backgroundTaskManager.requestSuspendDelay('完成当前对话任务', release);
      this.request = grant.requestId;
      if (this.request < 0 || grant.actualDelayTime <= 0) {
        this.leave();
        return;
      }
      hilog.info(0xD005, 'DSHClient', 'turn delay granted');
      this.deadline = setTimeout(release, Math.min(45000, grant.actualDelayTime));
      this.poll = setInterval(() => {
        if (!active()) release();
      }, 1000);
    } catch (_) {
      this.leave();
      hilog.warn(0xD005, 'DSHClient', 'turn delay unavailable');
    }
  }

  leave(): void {
    ++this.generation;
    if (this.poll >= 0) clearInterval(this.poll);
    if (this.deadline >= 0) clearTimeout(this.deadline);
    this.poll = -1;
    this.deadline = -1;
    const id = this.request;
    this.request = -1;
    if (id < 0) return;
    try {
      backgroundTaskManager.cancelSuspendDelay(id);
      hilog.info(0xD005, 'DSHClient', 'turn delay released');
    } catch (_) {
      hilog.warn(0xD005, 'DSHClient', 'turn delay already expired');
    }
  }
}
