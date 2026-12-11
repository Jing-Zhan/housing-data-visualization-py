import { marked, Renderer } from 'marked';

const ESCAPES = { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' };
const escapeHtml = text => String(text ?? '').replace(/[&<>"']/g, ch => ESCAPES[ch]);

// 只放行这几种链接；其余（javascript:、data: 等）退化成纯文本
const SAFE_LINK = /^(https?:\/\/|mailto:|\/|#)/i;

const renderer = new Renderer();

// 模型输出里的原始 HTML 一律转义：v-html 渲染 markdown 时不可能被注入标签
renderer.html = html => escapeHtml(html);

renderer.link = (href, title, text) => {
  const target = String(href ?? '');
  if (!SAFE_LINK.test(target)) return text;
  return `<a href="${escapeHtml(target)}" target="_blank" rel="noopener noreferrer">${text}</a>`;
};

// 不加载远程图片：既避免追踪像素，也避免图床挂掉时页面卡住
renderer.image = (href, title, text) => `<span class="md-image">[图片：${escapeHtml(text || '略')}]</span>`;

// marked 4.x 没有独立实例，这里用 per-call options，不污染 AiChat.vue 里对全局 marked 的设置
const OPTIONS = { gfm: true, breaks: true, renderer };

export function renderMarkdown(text) {
  return marked.parse(String(text ?? ''), OPTIONS);
}

export default renderMarkdown;
