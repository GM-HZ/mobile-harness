// This code runs inside the bundled DSH General Settings module.
function MobileHarnessNavigationRow(title, description, action, destination) {
	const css = DeveloperToolsRow_module_css_default;
	return react_jsx_runtime.jsxs("div", {
		className: css.row,
		children: [
			react_jsx_runtime.jsxs("div", {
				children: [
					react_jsx_runtime.jsx("div", {
						className: css.title,
						children: title,
					}),
					react_jsx_runtime.jsx("div", {
						className: css.description,
						children: description,
					}),
				],
			}),
			react_jsx_runtime.jsx(_deepseek_ai_dsh_client_ui_primitives_client.Button, {
				variant: "outline",
				size: "sm",
				onClick: () => window.location.assign(destination),
				children: action,
			}),
		],
	});
}

function MobileHarnessRecoveryRow() {
	const chinese = document.documentElement.lang.startsWith("zh");
	return MobileHarnessNavigationRow(chinese ? "运行时恢复" : "Runtime recovery",
		chinese ? "以安全模式或正常模式重新打开应用。" : "Reopen the app in safe or normal mode.",
		chinese ? "恢复选项" : "Recovery options", "/.mobile-harness/recovery");
}

function MobileHarnessGitHubRow() {
	const chinese = document.documentElement.lang.startsWith("zh");
	return MobileHarnessNavigationRow(chinese ? "Forge GitHub 账号" : "Forge GitHub account",
		chinese ? "管理此设备的 GitHub 授权。" : "Manage GitHub authorization on this device.",
		chinese ? "管理账号" : "Manage account", "/.mobile-harness/github");
}

function MobileHarnessNoticesRow() {
	const chinese = document.documentElement.lang.startsWith("zh");
	return MobileHarnessNavigationRow(chinese ? "版权与开源声明" : "Copyright and open source notices",
		chinese ? "查看 DeepSeek Harness 和随包组件的许可证。" : "See the licenses for DeepSeek Harness and bundled components.",
		chinese ? "查看声明" : "View notices", "/.mobile-harness/notices");
}

function registerMobileHarnessRecovery(ctx) {
	ctx.slots.inject("settings.general.item", () => ctx.slots.register({
		name: "settings.general.item",
		id: "mobile-harness-github",
		order: 97,
		locale: NS,
	}, MobileHarnessGitHubRow));
	ctx.slots.inject("settings.general.item", () => ctx.slots.register({
		name: "settings.general.item",
		id: "mobile-harness-recovery",
		order: 98,
		locale: NS,
	}, MobileHarnessRecoveryRow));
	ctx.slots.inject("settings.general.item", () => ctx.slots.register({
		name: "settings.general.item",
		id: "mobile-harness-notices",
		order: 100,
		locale: NS,
	}, MobileHarnessNoticesRow));
}
