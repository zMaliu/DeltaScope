const { request } = require("../core/request");

function fetchResources(category) {
  return request({ url: `/api/student/resources?category=${encodeURIComponent(category || "")}` });
}

function fetchResourceDetail(resourceId) {
  return request({ url: `/api/student/resources/${resourceId}` });
}

function fetchKnowledgeGraph(course) {
  return request({ url: `/api/student/knowledge-graph?course=${encodeURIComponent(course || "")}` });
}

module.exports = { fetchResources, fetchResourceDetail, fetchKnowledgeGraph };
