const { request } = require("../core/request");

// 目标模块接口封装（后端当前为骨架，调用返回 501；暂未接入页面）。
function createTask(payload) {
  return request({ url: "/api/supermath-ai/tasks", method: "POST", data: payload });
}

function fetchTask(taskId) {
  return request({ url: `/api/supermath-ai/tasks/${taskId}` });
}

module.exports = { createTask, fetchTask };
