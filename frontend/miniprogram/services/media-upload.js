const CONFIG = require("../core/config");
const session = require("../core/session");

function chooseAndCompressImages(count = 9) {
  return new Promise((resolve, reject) => {
    wx.chooseMedia({
      count,
      mediaType: ["image"],
      sourceType: ["album", "camera"],
      success: async (res) => {
        try {
          const files = res.tempFiles || [];
          const compressed = [];
          for (const item of files) {
            const data = await new Promise((ok, bad) => {
              wx.compressImage({
                src: item.tempFilePath,
                quality: 70,
                success: ok,
                fail: bad
              });
            });
            compressed.push(data.tempFilePath);
          }
          resolve(compressed);
        } catch (error) {
          reject(error);
        }
      },
      fail: reject
    });
  });
}

function uploadImage(filePath, uploadUrl) {
  return new Promise((resolve, reject) => {
    const token = session.getToken();
    wx.uploadFile({
      url: uploadUrl || `${CONFIG.BASE_URL}/api/media-upload/upload`,
      filePath,
      name: "file",
      header: {
        "Content-Type": "multipart/form-data",
        ...(token ? { Authorization: `Bearer ${token}` } : {})
      },
      success: (res) => {
        try {
          const data = JSON.parse(res.data || "{}");
          const url = data.data && data.data.url;
          if (data.code === 0 && url) {
            resolve(url);
            return;
          }
          reject(data);
        } catch (error) {
          reject(error);
        }
      },
      fail: reject
    });
  });
}

async function uploadImages(filePaths, uploadUrl) {
  const tasks = filePaths.map((item) => uploadImage(item, uploadUrl));
  return Promise.all(tasks);
}

function uploadFile(filePath) {
  return uploadImage(filePath, `${CONFIG.BASE_URL}/api/media-upload/upload`).then((url) => ({ url }));
}

module.exports = { chooseAndCompressImages, uploadImages, uploadFile };
