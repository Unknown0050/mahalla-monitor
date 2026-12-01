// Kredit kalkulyatori: imtiyozli davrda faqat foiz, keyin annuitet
(function () {
  const box = document.querySelector("[data-calc]");
  if (!box) return;
  const rate = parseFloat(box.dataset.rate), grace = parseInt(box.dataset.grace || "0", 10);
  const s = box.querySelector("[name=summa]"), m = box.querySelector("[name=muddat_oy]");
  const fmt = (n) => Math.round(n).toLocaleString("ru-RU").replace(/,/g, " ");
  const out = (k, v) => { const el = box.querySelector(`[data-out=${k}]`); if (el) el.textContent = v; };
  function calc() {
    const S = parseFloat(s.value) || 0, n = parseInt(m.value, 10) || 0, r = rate / 100 / 12;
    const g = Math.min(grace, Math.max(n - 1, 0)), k = n - g;
    if (!S || k <= 0) return;
    const interestOnly = S * r;
    const ann = r ? S * r / (1 - Math.pow(1 + r, -k)) : S / k;
    const total = interestOnly * g + ann * k;
    out("summa", fmt(S) + " so'm"); out("muddat", n + " oy");
    out("imtiyoz", g ? fmt(interestOnly) + " so'm" : "—");
    out("oylik", fmt(ann) + " so'm"); out("jami", fmt(total) + " so'm"); out("foiz", fmt(total - S) + " so'm");
  }
  [s, m].forEach((el) => el && el.addEventListener("input", calc));
  calc();
})();
