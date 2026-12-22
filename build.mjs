import {build} from 'esbuild';
await build({entryPoints:['main.mjs'],bundle:true,platform:'node',format:'esm',
  outfile:'connector.mjs',banner:{js:"import { createRequire } from 'node:module';const require=createRequire(import.meta.url);"}});
