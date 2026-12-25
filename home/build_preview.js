// Draws preview.png, the picture shown with a shared link (og:image): the home page's map beside the site's name.
//   NODE_PATH=tests/node_modules node home/build_preview.js     CHROMIUM=/path/to/chrome uses an installed browser
const fs = require('fs'), path = require('path'), { chromium } = require('playwright');
const ROOT = path.resolve(__dirname, '..'), page = fs.readFileSync(path.join(ROOT, 'index.html'), 'utf8');
const pick = name => JSON.parse(page.match(new RegExp('var ' + name + ' = (.*);\\n'))[1]);
const map = pick('DISTRICTS'), color = pick('BORO_COLOR'), [[lat0, lon0], [lat1, lon1]] = pick('BOUNDS');
const H = 590, squash = Math.cos((lat0 + lat1) / 2 * Math.PI / 180), k = H / (lat1 - lat0), W = (lon1 - lon0) * squash * k;
const xy = ([lon, lat]) => ((lon - lon0) * squash * k).toFixed(1) + ' ' + ((lat1 - lat) * k).toFixed(1);
const shapes = map.features.map(f => `<path d="${f.geometry.coordinates.map(poly => poly.map(ring => 'M' + ring.map(xy).join('L') + 'Z').join('')).join('')}"
  fill="${f.properties.special ? '#cbd5e1' : color[f.properties.boro]}" fill-opacity="${f.properties.special ? .6 : .78}"/>`).join('');
const html = `<body style="margin:0;width:1200px;height:630px;background:#f8fafc;overflow:hidden;position:relative;color:#0f172a;font-family:'Liberation Sans',Arial,sans-serif">
<svg width="${W}" height="${H}" style="position:absolute;right:24px;top:20px" stroke="#fff" stroke-width="1.2" stroke-linejoin="round" fill-rule="evenodd">${shapes}</svg>
<div style="position:absolute;left:60px;top:64px;width:560px">
<div style="font-size:60px;line-height:1.08;font-weight:700;letter-spacing:-1px">NYC Community Board Budget Requests</div>
<div style="font-size:29px;line-height:1.35;margin-top:26px;color:#475569;width:430px">What all 59 boards asked the City for, and how it answered</div></div></body>`;
(async () => {
  const b = await chromium.launch(process.env.CHROMIUM ? { executablePath: process.env.CHROMIUM } : {});
  const p = await b.newPage({ viewport: { width: 1200, height: 630 } });
  await p.setContent(html); await p.screenshot({ path: path.join(ROOT, 'preview.png') }); await b.close();
})();
