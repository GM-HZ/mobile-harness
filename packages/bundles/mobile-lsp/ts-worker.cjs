// Dedicated tsserver isolate. TypeScript's --useNodeIpc session expects
// process messages. Keep protocol traffic separate from CLI stdout/stderr.
'use strict';
const { parentPort, workerData } = require('node:worker_threads');
process.argv[1] = workerData.tsServerPath;
process.send = message => {
  parentPort.postMessage(message);
  return true;
};
parentPort.on('message', message => process.emit('message', message));
parentPort.once('close', () => process.emit('disconnect'));
require(workerData.tsServerPath);
