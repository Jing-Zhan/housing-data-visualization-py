// 开发环境请求 /api/... 转发到 Flask，保留 /api 前缀。
module.exports = {
  devServer: {
    proxy: {
      '/api': {
        target: 'http://127.0.0.1:5000',
        changeOrigin: true
      }
    }
  }
};
