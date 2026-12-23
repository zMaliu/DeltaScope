const { request } = require("../core/request");

function fetchCurrentQuestion() {
  return request({ url: "/api/weekly-practice/student/question/current" });
}

function fetchAnswerResult(questionId) {
  return request({ url: `/api/weekly-practice/student/answer/result?question_id=${questionId}` });
}

function submitAnswer(questionId, imageUrls) {
  return request({
    url: "/api/weekly-practice/student/answer/submit",
    method: "POST",
    data: { question_id: questionId, image_urls: imageUrls }
  });
}

function publishQuestion(payload) {
  return request({ url: "/api/weekly-practice/teacher/question/publish", method: "POST", data: payload });
}

function fetchPendingSubmissions() {
  return request({ url: "/api/weekly-practice/teacher/submissions/pending" });
}

function fetchSubmissionDetail(submissionId) {
  return request({ url: `/api/weekly-practice/teacher/submission/detail?submission_id=${submissionId}` });
}

function gradeSubmission({ submissionId, score, teacherComment }) {
  return request({
    url: "/api/weekly-practice/teacher/submission/grade",
    method: "POST",
    data: { submission_id: submissionId, score, teacher_comment: teacherComment }
  });
}

module.exports = {
  fetchCurrentQuestion,
  fetchAnswerResult,
  submitAnswer,
  publishQuestion,
  fetchPendingSubmissions,
  fetchSubmissionDetail,
  gradeSubmission
};
