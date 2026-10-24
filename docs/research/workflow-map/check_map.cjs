const fs = require('node:fs');
const path = require('node:path');
const input = process.argv[2];
const fragment = fs.readFileSync(input, 'utf8');
const executableScripts = [...fragment.matchAll(/<script(?![^>]*type="application\/json")[^>]*>([\s\S]*?)<\/script>/g)];
for (const match of executableScripts) new Function(match[1]);
const data = JSON.parse(fragment.match(/<script type="application\/json" id="uw-map-data">([\s\S]*?)<\/script>/)[1]);
const local = JSON.parse(fs.readFileSync(path.join(__dirname, 'reference-manifest.json'), 'utf8'));
for (const reference of local) {
  const embedded = data.references.find(r => r.id === reference.id);
  const bytes = Buffer.from(embedded.data.split(',')[1], 'base64');
  if (!bytes.equals(fs.readFileSync(path.join(__dirname, reference.local)))) throw new Error('Image mismatch: ' + reference.id);
}
const report = {syntax: 'valid', flows: data.flows.length, nodes: data.flows.reduce((n,f) => n+f.nodes.length,0), embeddedImages:local.length, bytes:Buffer.byteLength(fragment)};
console.log(JSON.stringify(report));
const qa = `<div class="viz-controls"><label class="form-label" for="qa-width">Preview width<select class="form-select" id="qa-width"><option value="736">736 px</option><option value="320">320 px</option><option value="1024">1024 px</option></select></label></div>
<div id="qa-container" style="width:736px;max-width:100%">${fragment}</div>
<script>document.getElementById('qa-width').addEventListener('change',function(){document.getElementById('qa-container').style.width=this.value+'px';});</script>`;
fs.writeFileSync(input.replace(/\.html$/, '-qa.html'), qa);
