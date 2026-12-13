import { AbilityConstant } from '@kit.AbilityKit';
import { webview } from '@kit.ArkWeb';
import { hilog } from '@kit.PerformanceAnalysisKit';

// Keep the document, session and JS timers alive. ArkWeb decides which
// reconstructible buffers it can give back without reloading the page.
export class WebMemory {
  private pending: number = -1;
  private lastTrim: number = 0;

  private ready: () => boolean;

  constructor(ready: () => boolean) {
    this.ready = ready;
  }

  cancel(): void {
    if (this.pending >= 0) clearTimeout(this.pending);
    this.pending = -1;
  }

  background(): void {
    if (this.pending >= 0 || !this.ready() || Date.now() - this.lastTrim < 60000) return;
    this.pending = setTimeout(() => {
      this.pending = -1;
      // Only request a full cache trim after a sustained switch. Keep the
      // active document and never manufacture a system memory-level event.
      this.trim(true);
    }, 5000);
  }

  pressure(level: AbilityConstant.MemoryLevel): void {
    if (level === AbilityConstant.MemoryLevel.MEMORY_LEVEL_UI_HIDDEN) return;
    this.cancel();
    this.trim(level === AbilityConstant.MemoryLevel.MEMORY_LEVEL_CRITICAL ||
      level === AbilityConstant.MemoryLevel.MEMORY_LEVEL_BACKGROUND_CRITICAL);
  }

  private trim(critical: boolean): void {
    if (!this.ready()) return;
    try {
      webview.WebviewController.trimMemoryByPressureLevel(critical ?
        webview.PressureLevel.MEMORY_PRESSURE_LEVEL_CRITICAL :
        webview.PressureLevel.MEMORY_PRESSURE_LEVEL_MODERATE);
      this.lastTrim = Date.now();
      hilog.info(0xD005, 'DSHClient', 'web cache trim requested critical=%{public}s', String(critical));
    } catch (_) {
      hilog.warn(0xD005, 'DSHClient', 'web cache trim unavailable');
    }
  }
}
