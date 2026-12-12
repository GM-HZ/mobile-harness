# HarmonyOS App 宿主

## 规则

- ArkTS 管生命周期、开关和装配。业务放 packages/runtime，客户端扩展优先 DSH plugin/bundle。嵌入式 Node 参数归原生层。分块状态仅用于解包、进度与计时。
- `DshEngine.ets` 管模式文件（`proot-seccomp-*`、`legacy-proot.enabled`）、复制与启动恢复。新增 rawfile 同步 `scripts/build/stage-harmonyos.py` 和消费端。原地解包前使旧标记失效，全部成功后原子发布。Store 启动清理旧 self/lab 工具，demo 扩展只删符合历史占位文件特征的文件。
- 启动失败保留 fast → compat 回退并展示错误。仅正常 Host 就绪后保存插件快照。安全模式保留旧快照，提供回滚和返回会话。系统启动窗口、启动页与恢复页共用白底鲸鱼。手动打开恢复选项时，服务就绪前可返回启动页。
- 凭据不落盘，hilog 不含 token 或账号。权限最小化，后台常驻默认关闭，用户开启才请求通知权限。远程入口仅 self/lab。AppGallery 以 `appgallery.patch.yml` 标识，使用原生归档，用户同意隐私说明后才启动。版权页展示锁定的 DeepSeek Harness 许可证和随包组件声明。
- App 代码或资源变化须通过打包、`variant_check.py` 和真机启动检查，确认 `mobile-harness-boot.json` 的 `pending` 为 false。启动流程变更另跑模拟器 nightly 和真机 G3 的 verify、exec、overlay，按[门禁手册](../../gates/README.md)留证。
- 主页面只在固定回环来源出现可见正文后结束启动页。就绪探测只传布尔结果，不记录标题或正文。初始化超过 30 秒或渲染进程退出时显示恢复页。仅在已通过隐私检查且本机服务地址为固定回环首页时提供重新连接。重建页面不重启 Host、不重送任务，旧页面回调不得影响新页面。
- 原生 Host 启动较慢时保留就绪检测，用户明确重开时取消旧轮询。只有校验过的新启动描述文件才能清除启动中的标记。
- DSH 依赖布局升级只迁移随包清单列出的旧副本。对照共享包清单，跳过链接及其他版本，重启可继续清理，不扫描用户插件、会话或工作区。
- 原生 Host 的快速轮询限于启动前 8 秒。服务就绪后恢复常规频率，异常与重开时取消定时器，保留原认证与首页检查。
- OfficeViews 只在 self 按需版普通会话监听私有请求。无请求不建 Web，禁止接入主页面控制器、任意导航、文件访问或通用 JS 桥。
