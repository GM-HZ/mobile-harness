'use strict';

const { isAbsolute, join, relative, sep } = require('node:path');

const environment = '鸿蒙本机的 DSH Host 与 Alpine 工作区环境分开。self 版受管项目已验证非交互 Bash、glob、grep、web_fetch 和 pnpm 离线纯 JS 包。';
const checks = [
  '文档转换先看 office 技能和 document_convert。LSP 需启用。Node 子进程可能受限，保留默认测试结果。',
  'Python 依赖清单仅表示安装。原生库需验证实际操作。未列出或未经实测的能力视为未知，可在授权范围内做小范围实测。遵守目录和审批限制，安装须有授权。',
].join('');

function createEnvironmentContext(workspace) {
  return {
    name: 'harmony-environment',
    inject: ['systemPrompt', 'workingDirectory'],
    apply(ctx) {
      ctx.systemPrompt.context({
        name: 'harmony:environment',
        order: ctx.systemPrompt.getContextOrder('WORKING_DIRECTORY') + 1,
        interpolate: false,
        text({ agent }) {
          const session = agent?.session;
          if (!session || ctx.workingDirectory.host(session) !== undefined) return '';

          const cwd = ctx.workingDirectory.get(session);
          let location = '当前会话目录归属未知。';
          if (typeof cwd === 'string' && isAbsolute(cwd)) {
            const offset = relative(workspace, cwd);
            const outside = offset === '..' || offset.startsWith('..' + sep) || isAbsolute(offset);
            location = outside
              ? '当前目录在受管工作区之外。旧项目可打开，执行命令请先选主工作区内项目。'
              : '当前目录位于受管工作区范围内。';
          }
          return [environment, location, checks].join('\n');
        },
      });
    },
  };
}

module.exports = createEnvironmentContext(join(__dirname, 'workspace-native'));
