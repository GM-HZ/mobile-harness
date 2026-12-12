import { receiveFiles } from '../runtime/MobileFiles';
import { AbilityConstant, UIAbility, Want } from '@kit.AbilityKit';
import { dshEngine } from '../runtime/DshEngine';
import { window } from '@kit.ArkUI';
import { hilog } from '@kit.PerformanceAnalysisKit';

export default class EntryAbility extends UIAbility {
  private initialWant?: Want;

  onCreate(want: Want, launchParam: AbilityConstant.LaunchParam): void {
    this.initialWant = want;
    this.handleStop(want?.parameters?.stopBackground === true);
  }

  onNewWant(want: Want): void {
    void receiveFiles(this.context, want);
    this.handleStop(want?.parameters?.stopBackground === true);
  }

  private handleStop(stop: boolean): void {
    if (stop) {
      hilog.info(0xD005, 'DSHClient', 'background stop action requested');
      void dshEngine.setBackgroundEnabled(this.context, false);
    }
  }

  onForeground(): void {
    hilog.info(0xD005, 'DSHClient', 'ability foreground');
  }
  onBackground(): void {
    hilog.info(0xD005, 'DSHClient', 'ability background');
  }
  onWindowStageCreate(stage: window.WindowStage): void {
    stage.loadContent('pages/Index');
    if (this.initialWant) void receiveFiles(this.context, this.initialWant);
    this.initialWant = undefined;
  }
}
