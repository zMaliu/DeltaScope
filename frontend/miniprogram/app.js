const CONFIG = require("./core/config");

App({
  globalData: {
    baseUrl: CONFIG.BASE_URL,
    logoUrl: CONFIG.LOGO_URL,
    communitySearch: false
  }
});
