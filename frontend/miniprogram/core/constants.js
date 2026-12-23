const ROLES = Object.freeze({
  STUDENT: "student",
  TEACHER: "teacher",
  ADMIN: "admin"
});

const STORAGE_KEYS = Object.freeze({
  LOGIN_USER: "loginUser",
  AUTH_TOKEN: "authToken"
});

const CHANNELS = Object.freeze([
  Object.freeze({ label: "提问答疑", value: "qa" }),
  Object.freeze({ label: "学习打卡", value: "checkin" }),
  Object.freeze({ label: "经验分享", value: "share" }),
  Object.freeze({ label: "师生指导", value: "mentor" })
]);

const CHANNEL_LABELS = Object.freeze(
  CHANNELS.reduce((labels, item) => {
    labels[item.value] = item.label;
    return labels;
  }, {})
);

const ROUTES = Object.freeze({
  LOGIN: "/pages/auth/login/index",
  REGISTER: "/pages/auth/register/index",
  PROFILE: "/pages/user/profile/index",
  USER_INFO: "/pages/user/info/index",
  USER_AI_SETTINGS: "/pages/user/ai-settings/index",
  ADMIN_PERMISSION: "/pages/admin/permission/index",
  STUDENT_HALL: "/pages/student/hall/index",
  STUDENT_SUBMIT: "/pages/student/submit/index",
  STUDENT_RANKING: "/pages/student/ranking/index",
  STUDENT_FORUM: "/pages/student/forum/index",
  STUDENT_COMPOSE: "/pages/student/compose/index",
  STUDENT_GRAPH: "/pages/student/graph/index",
  STUDENT_RESOURCES: "/pages/student/resources/index",
  STUDENT_LEARNING: "/pages/student/learning/index",
  STUDENT_NOTE: "/pages/student/note/index",
  STUDENT_SUPERMATH: "/pages/student/supermath/index",
  STUDENT_STUDY: "/pages/student/study/index",
  STUDENT_CARD: "/pages/student/card/index",
  STUDENT_CARDS: "/pages/student/cards/index",
  STUDENT_REVIEW: "/pages/student/review/index",
  TEACHER_LIST: "/pages/teacher/list/index",
  TEACHER_DETAIL: "/pages/teacher/detail/index",
  TEACHER_PUBLISH: "/pages/teacher/publish/index"
});

module.exports = { ROLES, STORAGE_KEYS, CHANNELS, CHANNEL_LABELS, ROUTES };
