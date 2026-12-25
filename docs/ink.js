"use strict";

function image(glyph, mini = false) {
  const points = glyph.ink.flat();
  const xs = points.map((p) => p[0]),
    ys = points.map((p) => p[1]);
  const cx = (Math.min(...xs) + Math.max(...xs)) / 2;
  const mid = (Math.min(...ys) + Math.max(...ys)) / 2;
  const h = mini
    ? Math.max(50, Math.max(...ys) - Math.min(...ys), Math.max(...xs) - Math.min(...xs)) * 1.35
    : Math.max(
        144,
        2.25 * Math.max(...ys.map((y) => Math.abs(y - 101))),
        2.1 * Math.max(...xs.map((x) => Math.abs(x - cx))),
      );
  const y = (mini ? mid : 101) - h / 2;
  const paths = glyph.ink
    .map((stroke) => {
      const d = stroke.length === 1 ? "M" + stroke[0] + "l0.1 0" : "M" + stroke.join(" L");
      return '<path pathLength="1" d="' + d + '"/>';
    })
    .join("");
  return (
    '<svg aria-hidden="true" viewBox="' +
    [cx - h / 2, y, h, h].join(" ") +
    '" fill="none" stroke="currentColor" stroke-width="' +
    (mini ? h * 0.051 : 3.5) +
    '" stroke-linecap="round" stroke-linejoin="round">' +
    paths +
    "</svg>"
  );
}
