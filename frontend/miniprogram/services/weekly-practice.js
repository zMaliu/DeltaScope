const { request } = require("../core/request");

function fetchCurrentQuestion() {
  return request({ url: "/api/weekly-practice/student/question/current" });
}

function fetchAnswerResult(questionId) {
  return request({ url: `/api/weekly-practice/student/answer/result?question_id=${questionId}` });
}

function submitAnswer(questionId, imageUrls, answerText = "") {
  const data = { question_id: questionId, image_urls: imageUrls };
  if (answerText) data.answer_text = answerText;
  return request({
    url: "/api/weekly-practice/student/answer/submit",
    method: "POST",
    data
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

function requestHint(questionId, currentStep) {
  return request({
    url: "/api/weekly-practice/student/hint",
    method: "POST",
    data: { question_id: questionId, current_step: currentStep || "" }
  });
}

function fetchSubmissionReview(submissionId) {
  return request({ url: `/api/weekly-practice/student/submission/${submissionId}/review` });
}

function generateSubmissionReview(submissionId) {
  return request({
    url: `/api/weekly-practice/student/submission/${submissionId}/review`,
    method: "POST",
    data: {}
  });
}

module.exports = {
  fetchCurrentQuestion,
  fetchAnswerResult,
  submitAnswer,
  publishQuestion,
  fetchPendingSubmissions,
  fetchSubmissionDetail,
  gradeSubmission,
  requestHint,
  fetchSubmissionReview,
  generateSubmissionReview
};
