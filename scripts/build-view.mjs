import {build} from 'esbuild';
import {readFile,writeFile} from 'node:fs/promises';
const b=process.argv[2]==='b';
const result=await build({entryPoints:[b?'apps/app_b/review.js':'view/index.js'],bundle:true,write:false,format:'iife',platform:'browser',target:'es2022',minify:true});
const template=await readFile(b?'apps/app_b/review.html':'view/template.html','utf8');
await writeFile(b?'.mcp-review.html':'.mcp-view.html',template.replace('/* BUNDLE */',()=>result.outputFiles[0].text.replace(/<\/script/gi,'<\\/script')));
console.log('Built '+(b?'.mcp-review.html':'.mcp-view.html'));
