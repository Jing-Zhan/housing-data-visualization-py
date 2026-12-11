import axios from "axios";


const axiosInstance = axios.create({
    // 相对路径：开发环境走 vue.config.js 的代理，打包后与后端同域，
    // 避免写死 8080 端口后与其它本地服务（如 Spring 应用）冲突。
    baseURL: '/api',
    timeout:10000,
})

axiosInstance.interceptors.request.use(
    (config) => {
        return config;
    },
    (error) => {
        return Promise.reject(error);
    } 
);
axiosInstance.interceptors.response.use(
    (response) => {
        return response.data;
    },
    (error) => {
        return Promise.reject(error);
    }
);

export default axiosInstance;