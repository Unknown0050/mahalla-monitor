/* Mahalla Monitor — grafiklar uchun yordamchi (Chart.js ustida).
   Ranglar CSS tokenlaridan olinadi; mavzu almashganda grafiklar qayta chiziladi. */
(function () {
  const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  const makers = [];
  const MM = {
    pal() {
      return {
        accent: css("--accent"), saffron: css("--saffron"), ok: css("--ok"), crit: css("--crit"),
        info: css("--info"), muted: css("--muted"), line: css("--line"), fg: css("--fg"),
        surface: css("--surface"), bg: css("--bg"), c3: css("--c3"), c4: css("--c4"),
      };
    },
    alpha(hex, a) {
      const h = hex.replace("#", "");
      const n = parseInt(h.length === 3 ? h.split("").map((c) => c + c).join("") : h, 16);
      return `rgba(${(n >> 16) & 255},${(n >> 8) & 255},${n & 255},${a})`;
    },
    defaults() {
      if (!window.Chart) return;
      const p = MM.pal(), d = Chart.defaults;
      d.font.family = getComputedStyle(document.body).fontFamily;
      d.font.size = 12;
      d.color = p.muted;
      d.borderColor = MM.alpha(p.line.startsWith("#") ? p.line : "#888888", 0.7);
      d.plugins.legend.labels.usePointStyle = true;
      d.plugins.legend.labels.boxWidth = 8;
      d.plugins.legend.labels.padding = 14;
      Object.assign(d.plugins.tooltip, {
        backgroundColor: p.fg, titleColor: p.surface, bodyColor: p.surface, padding: 10,
        cornerRadius: 8, boxPadding: 4, usePointStyle: true, titleFont: { weight: "600" },
      });
      d.animation.duration = window.matchMedia("(prefers-reduced-motion: reduce)").matches ? 0 : 700;
    },
    chart(id, build) {
      const el = document.getElementById(id);
      if (!el || !window.Chart) return;
      const make = () => {
        if (el._c) el._c.destroy();
        el._c = new Chart(el, build(MM.pal()));
      };
      makers.push(make);
      make();
    },
    // Halqa markazidagi yozuv
    centerText(top, bottom) {
      return {
        id: "center",
        afterDraw(c) {
          const { ctx, chartArea: a } = c;
          if (!a) return;
          const p = MM.pal(), x = (a.left + a.right) / 2, y = (a.top + a.bottom) / 2;
          ctx.save();
          ctx.textAlign = "center";
          ctx.fillStyle = p.fg;
          ctx.font = `700 26px ${getComputedStyle(document.body).fontFamily}`;
          ctx.fillText(top, x, y + 4);
          ctx.fillStyle = p.muted;
          ctx.font = `500 12px ${getComputedStyle(document.body).fontFamily}`;
          ctx.fillText(bottom, x, y + 24);
          ctx.restore();
        },
      };
    },
    data(id) {
      const el = document.getElementById(id);
      return el ? JSON.parse(el.textContent) : null;
    },
  };
  const redraw = () => { MM.defaults(); makers.forEach((m) => m()); };
  document.addEventListener("mm-theme", redraw);
  window.matchMedia("(prefers-color-scheme: dark)").addEventListener("change", redraw);
  MM.defaults();
  window.MM = MM;
})();
