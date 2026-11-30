/**
 * 让 Markdown 里直接写 ```mermaid 代码块也能渲染成图。
 *
 * 背景：
 *   Hexo 的高亮器不认识 mermaid，会把它当普通代码块渲染成
 *   <figure class="highlight plaintext"><table><td class="code"><pre><span class="line">…
 *   而 NexT 的前端脚本只认 <pre class="mermaid">，
 *   所以这里在渲染后把这类 figure 还原成 <pre class="mermaid">原文</pre>。
 *
 * 为什么在 after_post_render：
 *   before_post_render 阶段拿到的 data.content 已经是渲染后的 HTML 了，
 *   匹配不到 ```mermaid 原文。
 *
 * 识别方式：
 *   取代码正文首行的关键字（flowchart / sequenceDiagram / …），
 *   这样不会误伤其它 plaintext 代码块。
 */

'use strict';

const FIGURE_BLOCK = /<figure class="highlight ([a-z0-9+#-]+)">([\s\S]*?)<\/figure>/g;

const MERMAID_KEYWORDS = /^\s*(flowchart|graph|sequenceDiagram|classDiagram|stateDiagram(?:-v2)?|erDiagram|gantt|pie|journey|gitGraph|mindmap|timeline|quadrantChart|xychart(?:-beta)?|sankey(?:-beta)?|block(?:-beta)?|C4Context|C4Container|requirementDiagram|zenuml)\b/;

const ENTITIES = {
  '&lt;': '<',
  '&gt;': '>',
  '&quot;': '"',
  '&#39;': "'",
  '&amp;': '&'
};

function unescapeHtml(text) {
  // &amp; 必须最后替换，避免 &amp;lt; 被二次解码
  return text.replace(/&(lt|gt|quot|#39|amp);/g, match => ENTITIES[match]);
}

/** 放回 HTML 时再转义，保证 mermaid 拿到的是字面量（例如标签里要写 <br/>）。 */
function escapeHtml(text) {
  return text
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;');
}

/** 从高亮器输出里抽出纯代码文本：只取代码列，去掉行内 span，<br> 换行。 */
function extractCode(block) {
  const codeCell = block.match(/<td class="code">[\s\S]*?<pre>([\s\S]*?)<\/pre>/);
  const inner = codeCell ? codeCell[1] : block;
  return unescapeHtml(
    inner
      .replace(/<br\s*\/?>/gi, '\n')
      .replace(/<[^>]+>/g, '')
  ).replace(/^\n+|\n+$/g, '');
}

hexo.extend.filter.register('after_post_render', data => {
  if (!data.content || data.content.indexOf('<figure class="highlight') === -1) {
    return data;
  }

  data.content = data.content.replace(FIGURE_BLOCK, (match, lang, inner) => {
    const code = extractCode(inner);
    if (!MERMAID_KEYWORDS.test(code)) {
      return match;
    }
    hexo.log.debug(`[mermaid-fence] ${data.source || '?'} 转换一张 mermaid 图`);
    return `<pre class="mermaid">${escapeHtml(code)}</pre>`;
  });

  return data;
});
