(function () {
  var STYLE_ID = 'wk-chart-style';
  function ensureStyle() {
    if (document.getElementById(STYLE_ID)) return;
    var s = document.createElement('style');
    s.id = STYLE_ID;
    s.textContent = [
      '.wk-chartcard{background:linear-gradient(180deg,#FFFDF8,#FBF6EC);border:1px solid #EDE3D0;border-radius:24px;margin-top:14px;padding:16px 14px 12px;box-shadow:0 8px 28px rgba(19,49,92,.06)}',
      '.wk-chart-head{display:flex;align-items:center;justify-content:space-between;gap:8px;flex-wrap:wrap}',
      '.wk-chart-head h4{margin:0;font-size:15px;font-weight:900;color:#20304D;letter-spacing:-.02em}',
      '.wk-chart-leg{display:flex;align-items:center;gap:10px;font-size:12px;font-weight:800;color:#4A453C}',
      '.wk-chart-leg i{display:inline-block;width:9px;height:9px;border-radius:50%;margin-right:4px;vertical-align:-1px}',
      '.wk-chart-leg .s i{background:#D93B2B}',
      '.wk-chart-leg .c i{background:#1E4B8F}',
      '.wk-chart-leg .l i{background:#1D8348}',
      '.wk-chart-ctrl{display:flex;align-items:center;justify-content:space-between;gap:6px;margin-top:10px;flex-wrap:wrap}',
      '.wk-chart-rng,.wk-chart-mod{display:flex;gap:4px;background:#F3EBD8;border-radius:10px;padding:3px}',
      '.wk-chart-ctrl button{border:0;background:transparent;color:#5D5446;font-size:11.5px;font-weight:800;padding:5px 9px;border-radius:8px;cursor:pointer;white-space:nowrap}',
      '.wk-chart-ctrl button.on{background:#20304D;color:#FFFDF9;box-shadow:0 2px 6px rgba(32,48,77,.18)}',
      '.wk-chart-read{margin-top:8px;height:40px;font-size:12.5px;line-height:1.35;font-weight:800;color:#4A453C;display:flex;align-items:center;align-content:center;gap:2px 10px;flex-wrap:wrap;overflow:hidden;font-variant-numeric:tabular-nums}',
      '.wk-chart-read span{white-space:nowrap}',
      '.wk-chart-read .dt{color:#20304D}',
      '.wk-chart-read .s{color:#D93B2B}',
      '.wk-chart-read .c{color:#1E4B8F}',
      '.wk-chart-read .l{color:#166E3C}',
      '.wk-chart-box{position:relative;margin-top:6px;width:100%;height:230px;touch-action:pan-y;user-select:none;-webkit-user-select:none}',
      '.wk-chart-box.zoomed{touch-action:none}',
      '.wk-chart-reset{position:absolute;right:42px;top:6px;z-index:2;display:none;border:1px solid #EAE0CC;background:rgba(255,253,249,.95);color:#4A453C;font-size:11px;font-weight:800;border-radius:999px;padding:4px 10px;box-shadow:0 2px 6px rgba(150,130,95,.18);cursor:pointer}',
      '.wk-chart-box.zoomed .wk-chart-reset{display:block}',
      '.wk-chart-box canvas{width:100%;height:100%;display:block}',
      '.wk-chart-tip{position:absolute;top:6px;z-index:4;pointer-events:none;background:#1B365D;color:#FFFDF8;border-radius:12px;padding:8px 11px;font-size:12px;font-weight:800;line-height:1.45;box-shadow:0 8px 20px rgba(19,49,92,.28);white-space:nowrap;font-variant-numeric:tabular-nums}',
      '.wk-chart-tip b{display:block;font-size:12.5px;color:#FFE8B0;margin-bottom:2px}',
      '.wk-chart-tip .s{color:#FF9C92;display:block}',
      '.wk-chart-tip .c{color:#9AC5FF;display:block}',
      '.wk-chart-tip .l{color:#7EE7A8;display:block}',
      '.wk-chart-sub{margin:6px 0 0;font-size:11px;color:#8A7E6A;font-weight:700}'
    ].join('');
    document.head.appendChild(s);
  }

  window.mountWeeklyChart = function (containerId) {
    var host = document.getElementById(containerId);
    if (!host) return;
    ensureStyle();

    var WKC = { rng: 'all', mode: 'rate', hoverIdx: -1, z0: 0, z1: 1, weeks: [], loanMap: {} };

    function buildLoanMap(auc) {
      var map = {};
      var h = auc && auc.history;
      if (!h || !h.from || !Array.isArray(h.loanRates)) return map;
      var sy = +h.from.slice(0, 4), sm = +h.from.slice(5, 7);
      for (var i = 0; i < h.loanRates.length; i++) {
        var m0 = (sm - 1) + i;
        var y = sy + Math.floor(m0 / 12), m = (m0 % 12) + 1;
        var ym = y + '-' + (m < 10 ? '0' + m : '' + m);
        if (h.loanRates[i] != null) map[ym] = +h.loanRates[i];
      }
      return map;
    }

    function series() {
      if (!WKC.weeks.length) return [];
      var sIdx = 100, cIdx = 100;
      var full = WKC.weeks.map(function (w) {
        var sv = typeof w.seoul === 'number' ? w.seoul : null;
        var cv = typeof w.capital === 'number' ? w.capital : null;
        if (sv != null) sIdx = sIdx * (1 + sv / 100);
        if (cv != null) cIdx = cIdx * (1 + cv / 100);
        var lv = WKC.loanMap[w.baseDate.slice(0, 7)];
        return { d: w.baseDate, s: sv, c: cv, si: sIdx, ci: cIdx, l: lv != null ? lv : null };
      });
      if (WKC.rng === 'all') return full;
      var lastY = +full[full.length - 1].d.slice(0, 4);
      var yrs = WKC.rng === '10y' ? 10 : (WKC.rng === '5y' ? 5 : 1);
      var cut = (lastY - yrs) + full[full.length - 1].d.slice(4);
      return full.filter(function (p) { return p.d >= cut; });
    }

    function draw() {
      var cv = host.querySelector('#wkChartCanvas');
      var read = host.querySelector('#wkChartRead');
      var box = host.querySelector('#wkChartBox');
      if (!cv) return;
      var allPts = series();
      if (!allPts.length) return;
      var i0 = Math.max(0, Math.min(allPts.length - 2, Math.floor(WKC.z0 * (allPts.length - 1))));
      var i1 = Math.max(i0 + 1, Math.min(allPts.length - 1, Math.ceil(WKC.z1 * (allPts.length - 1))));
      var isZoomed = WKC.z0 > 0.005 || WKC.z1 < 0.995;
      if (box) box.classList.toggle('zoomed', isZoomed);
      var pts = allPts.slice(i0, i1 + 1);
      var rect = cv.parentElement.getBoundingClientRect();
      var w = Math.max(260, Math.round(rect.width || 320)), h = Math.max(180, Math.round(rect.height || 230));
      var dpr = Math.max(window.devicePixelRatio || 1, 2);
      if (cv.width !== w * dpr || cv.height !== h * dpr) { cv.width = w * dpr; cv.height = h * dpr; }
      var g = cv.getContext('2d');
      g.setTransform(dpr, 0, 0, dpr, 0, 0);
      g.clearRect(0, 0, w, h);

      var pad = { l: 42, r: 36, t: 12, b: 24 };
      var pw = w - pad.l - pad.r, ph = h - pad.t - pad.b;
      var isCum = WKC.mode === 'cum';
      var vals = [], lvals = [];
      pts.forEach(function (p) {
        var a = isCum ? p.si : p.s, b = isCum ? p.ci : p.c;
        if (a != null) vals.push(a);
        if (b != null) vals.push(b);
        if (p.l != null) lvals.push(p.l);
      });
      var minV = Math.min.apply(null, vals), maxV = Math.max.apply(null, vals);
      if (!isCum) { minV = Math.min(minV, -0.2); maxV = Math.max(maxV, 0.2); }
      var span = Math.max(0.1, maxV - minV);
      minV -= span * 0.08; maxV += span * 0.08;
      var rawMinL = lvals.length ? Math.min.apply(null, lvals) : 2;
      var rawMaxL = lvals.length ? Math.max.apply(null, lvals) : 8;
      var rawSpanL = Math.max(0.2, rawMaxL - rawMinL);
      var rawStepL = rawSpanL / 4;
      var stepL = rawStepL <= 0.1 ? 0.1 : (rawStepL <= 0.2 ? 0.2 : (rawStepL <= 0.5 ? 0.5 : (rawStepL <= 1 ? 1 : Math.ceil(rawStepL))));
      var minL = Math.max(0, Math.floor((rawMinL - rawSpanL * 0.05) / stepL) * stepL);
      var maxL = Math.ceil((rawMaxL + rawSpanL * 0.05) / stepL) * stepL;
      if (maxL <= minL) maxL = minL + stepL * 4;
      function xOf(i) { return pad.l + (pts.length === 1 ? pw / 2 : (i / (pts.length - 1)) * pw); }
      function yOf(v) { return pad.t + ((maxV - v) / (maxV - minV)) * ph; }
      function yOfL(v) { return pad.t + ((maxL - v) / (maxL - minL)) * ph; }

      var baseVal = isCum ? 100 : 0;
      var hasBase = minV < baseVal && maxV > baseVal;
      var yBase = hasBase ? yOf(baseVal) : null;
      g.lineWidth = 1;
      g.font = '700 10.5px sans-serif';
      g.textBaseline = 'middle';
      for (var k = 0; k <= 4; k++) {
        var gv = minV + ((maxV - minV) * k / 4);
        var gy = yOf(gv);
        g.strokeStyle = 'rgba(138,126,106,0.16)';
        g.beginPath(); g.moveTo(pad.l, gy); g.lineTo(w - pad.r, gy); g.stroke();
        if (!hasBase || Math.abs(gy - yBase) >= 12) {
          g.textAlign = 'right';
          g.fillStyle = gv > baseVal + 0.005 ? '#C62828' : (gv < baseVal - 0.005 ? '#1548A0' : '#20304D');
          g.fillText(isCum ? gv.toFixed(0) : (gv > 0 ? '+' : '') + gv.toFixed(1) + '%', pad.l - 5, gy);
        }
      }
      if (lvals.length) {
        g.textAlign = 'left';
        g.fillStyle = '#166E3C';
        var lastLY = 9999;
        for (var lvTick = minL; lvTick <= maxL + stepL * 0.01; lvTick += stepL) {
          var lgy = yOfL(lvTick);
          if (Math.abs(lastLY - lgy) >= 18) {
            g.fillText(lvTick.toFixed(1) + '%', w - pad.r + 4, lgy);
            lastLY = lgy;
          }
        }
      }
      if (hasBase) {
        g.save();
        g.strokeStyle = 'rgba(32,48,77,0.68)';
        g.lineWidth = 1.6;
        g.beginPath(); g.moveTo(pad.l, yBase); g.lineTo(w - pad.r, yBase); g.stroke();
        g.font = '900 11.5px sans-serif';
        g.textAlign = 'right';
        g.textBaseline = 'middle';
        g.fillStyle = '#20304D';
        g.fillText(isCum ? '100' : '0%', pad.l - 5, yBase);
        g.restore();
      }

      g.textAlign = 'center';
      g.textBaseline = 'top';
      g.fillStyle = '#7A6F5D';
      var lastLabelX = -999, prevKey = '';
      var showMonth = pts.length <= 160;
      pts.forEach(function (p, i) {
        var key = showMonth ? p.d.slice(0, 7) : p.d.slice(0, 4);
        if (key !== prevKey) {
          prevKey = key;
          var xx = xOf(i);
          if (xx - lastLabelX >= 42 && xx <= w - pad.r - 14) {
            g.fillText(showMonth ? (p.d.slice(2, 4) + '.' + p.d.slice(5, 7)) : (p.d.slice(2, 4) + '년'), xx, h - pad.b + 6);
            lastLabelX = xx;
          }
        }
      });

      function drawLine(key, color, yFn, lw) {
        g.save();
        g.strokeStyle = color;
        g.lineWidth = lw || 1.75;
        g.lineJoin = 'round';
        g.lineCap = 'round';
        g.beginPath();
        var started = false;
        pts.forEach(function (p, i) {
          var v = p[key];
          if (v == null) { started = false; return; }
          var xx = xOf(i), yy = yFn(v);
          if (!started) { g.moveTo(xx, yy); started = true; } else g.lineTo(xx, yy);
        });
        g.stroke();
        g.restore();
      }
      if (lvals.length) drawLine('l', 'rgba(29,131,72,0.88)', yOfL, 1.65);
      drawLine(isCum ? 'ci' : 'c', '#1E4B8F', yOf, 1.75);
      drawLine(isCum ? 'si' : 's', '#D93B2B', yOf, 1.75);

      var mark = WKC.hoverIdx >= 0 && WKC.hoverIdx < pts.length ? WKC.hoverIdx : pts.length - 1;
      var mp = pts[mark];
      var mx = xOf(mark);
      g.save();
      g.strokeStyle = 'rgba(205,155,58,0.75)';
      g.lineWidth = 1.2;
      g.setLineDash([3, 3]);
      g.beginPath(); g.moveTo(mx, pad.t); g.lineTo(mx, h - pad.b); g.stroke();
      g.restore();
      [
        { v: mp.l, col: '#1D8348', fn: yOfL },
        { v: isCum ? mp.ci : mp.c, col: '#1E4B8F', fn: yOf },
        { v: isCum ? mp.si : mp.s, col: '#D93B2B', fn: yOf }
      ].forEach(function (it) {
        if (it.v == null) return;
        g.beginPath(); g.arc(mx, it.fn(it.v), 4, 0, Math.PI * 2);
        g.fillStyle = it.col; g.fill();
        g.lineWidth = 1.5; g.strokeStyle = '#FFFDF8'; g.stroke();
      });
      if (read) {
        var svTxt = mp.s == null ? '–' : (isCum ? mp.si.toFixed(1) : (mp.s > 0 ? '+' : '') + mp.s.toFixed(2) + '%');
        var cvTxt = mp.c == null ? '–' : (isCum ? mp.ci.toFixed(1) : (mp.c > 0 ? '+' : '') + mp.c.toFixed(2) + '%');
        var lvTxt = mp.l == null ? '–' : mp.l.toFixed(2) + '%';
        read.innerHTML = '<span class="dt">' + mp.d.replace(/-/g, '.') + '</span>'
          + '<span class="s">서울 ' + svTxt + '</span>'
          + '<span class="c">수도권 ' + cvTxt + '</span>'
          + '<span class="l">대출 ' + lvTxt + '</span>';
      }
      var tip = host.querySelector('#wkChartTip');
      if (tip) {
        if (WKC.hoverIdx >= 0) {
          var svT = mp.s == null ? '–' : (isCum ? mp.si.toFixed(1) : (mp.s > 0 ? '+' : '') + mp.s.toFixed(2) + '%');
          var cvT = mp.c == null ? '–' : (isCum ? mp.ci.toFixed(1) : (mp.c > 0 ? '+' : '') + mp.c.toFixed(2) + '%');
          var lvT = mp.l == null ? '–' : mp.l.toFixed(2) + '%';
          tip.innerHTML = '<b>' + mp.d.replace(/-/g, '.') + '</b>'
            + '<span class="s">서울 ' + svT + '</span>'
            + '<span class="c">수도권 ' + cvT + '</span>'
            + '<span class="l">대출금리 ' + lvT + '</span>';
          tip.hidden = false;
          var tw = tip.offsetWidth || 128;
          var tx = mx > w / 2 ? mx - tw - 10 : mx + 10;
          tip.style.left = Math.max(pad.l, Math.min(w - pad.r - tw, tx)) + 'px';
        } else {
          tip.hidden = true;
        }
      }
    }

    function zoomBy(centerFrac, factor) {
      var span = Math.max(0.03, Math.min(1, (WKC.z1 - WKC.z0) / factor));
      var c = WKC.z0 + centerFrac * (WKC.z1 - WKC.z0);
      var n0 = c - centerFrac * span, n1 = n0 + span;
      if (n0 < 0) { n1 -= n0; n0 = 0; }
      if (n1 > 1) { n0 -= (n1 - 1); n1 = 1; }
      WKC.z0 = Math.max(0, n0); WKC.z1 = Math.min(1, n1);
      if (WKC.z1 - WKC.z0 >= 0.99) { WKC.z0 = 0; WKC.z1 = 1; }
      WKC.hoverIdx = -1;
      draw();
    }

    function renderShell() {
      host.innerHTML =
        '<div class="wk-chartcard">'
        + '<div class="wk-chart-head"><h4>2006~현재 서울 · 수도권 · 대출금리</h4>'
        + '<div class="wk-chart-leg"><span class="s"><i></i>서울</span><span class="c"><i></i>수도권</span><span class="l"><i></i>대출금리</span></div></div>'
        + '<div class="wk-chart-ctrl">'
        + '<div class="wk-chart-rng">'
        + '<button type="button" data-wkrng="all" class="on">전체</button>'
        + '<button type="button" data-wkrng="10y">10년</button>'
        + '<button type="button" data-wkrng="5y">5년</button>'
        + '<button type="button" data-wkrng="1y">1년</button>'
        + '</div>'
        + '<div class="wk-chart-mod">'
        + '<button type="button" data-wkcmode="rate" class="on">변동률 %</button>'
        + '<button type="button" data-wkcmode="cum">누적(06=100)</button>'
        + '</div></div>'
        + '<div class="wk-chart-read" id="wkChartRead"></div>'
        + '<div class="wk-chart-box" id="wkChartBox"><canvas id="wkChartCanvas"></canvas><div class="wk-chart-tip" id="wkChartTip" hidden></div><button type="button" class="wk-chart-reset" id="wkChartReset">원래대로</button></div>'
        + '<p class="wk-chart-sub">※ 2006.01~2012.04는 월간 변동률, 2012.05~현재는 주간 변동률 · 두 손가락·더블탭으로 확대, 터치로 수치 확인</p>'
        + '</div>';

      host.querySelectorAll('[data-wkrng]').forEach(function (b) {
        b.addEventListener('click', function () {
          WKC.rng = b.getAttribute('data-wkrng');
          WKC.hoverIdx = -1; WKC.z0 = 0; WKC.z1 = 1;
          host.querySelectorAll('[data-wkrng]').forEach(function (x) { x.classList.toggle('on', x === b); });
          draw();
        });
      });
      host.querySelectorAll('[data-wkcmode]').forEach(function (b) {
        b.addEventListener('click', function () {
          WKC.mode = b.getAttribute('data-wkcmode');
          host.querySelectorAll('[data-wkcmode]').forEach(function (x) { x.classList.toggle('on', x === b); });
          draw();
        });
      });
      var rst = host.querySelector('#wkChartReset');
      if (rst) rst.addEventListener('click', function (e) {
        e.stopPropagation(); WKC.z0 = 0; WKC.z1 = 1; WKC.hoverIdx = -1; draw();
      });

      var cv = host.querySelector('#wkChartCanvas');
      if (cv) {
        var pinch = null, pan = null, lastTap = 0;
        function fracOf(clientX) {
          var r = cv.getBoundingClientRect();
          var pw = Math.max(1, r.width - 78);
          return Math.min(1, Math.max(0, (clientX - r.left - 42) / pw));
        }
        function pickAt(clientX) {
          var allPts = series(); if (!allPts.length) return;
          var i0 = Math.max(0, Math.min(allPts.length - 2, Math.floor(WKC.z0 * (allPts.length - 1))));
          var i1 = Math.max(i0 + 1, Math.min(allPts.length - 1, Math.ceil(WKC.z1 * (allPts.length - 1))));
          WKC.hoverIdx = Math.round(fracOf(clientX) * (i1 - i0));
          draw();
        }
        cv.addEventListener('touchstart', function (e) {
          if (e.touches.length === 2) {
            e.preventDefault();
            var a = e.touches[0], b = e.touches[1];
            pinch = { d: Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) || 1,
                      z0: WKC.z0, z1: WKC.z1, cf: fracOf((a.clientX + b.clientX) / 2) };
            pan = null;
          } else if (e.touches.length === 1) {
            var now = Date.now(), tx = e.touches[0].clientX;
            if (now - lastTap < 280) {
              e.preventDefault();
              if (WKC.z0 > 0.005 || WKC.z1 < 0.995) { WKC.z0 = 0; WKC.z1 = 1; WKC.hoverIdx = -1; draw(); }
              else zoomBy(fracOf(tx), 2.8);
              lastTap = 0;
              return;
            }
            lastTap = now;
            if (WKC.z0 > 0.005 || WKC.z1 < 0.995) pan = { x: tx, z0: WKC.z0, z1: WKC.z1, moved: false };
            else pickAt(tx);
          }
        }, { passive: false });
        cv.addEventListener('touchmove', function (e) {
          if (e.touches.length === 2 && pinch) {
            e.preventDefault();
            var a = e.touches[0], b = e.touches[1];
            var d = Math.hypot(a.clientX - b.clientX, a.clientY - b.clientY) || 1;
            var baseSpan = pinch.z1 - pinch.z0;
            var span = Math.max(0.03, Math.min(1, baseSpan * (pinch.d / d)));
            var c = pinch.z0 + pinch.cf * baseSpan;
            var n0 = c - pinch.cf * span, n1 = n0 + span;
            if (n0 < 0) { n1 -= n0; n0 = 0; }
            if (n1 > 1) { n0 -= (n1 - 1); n1 = 1; }
            WKC.z0 = Math.max(0, n0); WKC.z1 = Math.min(1, n1);
            if (WKC.z1 - WKC.z0 >= 0.99) { WKC.z0 = 0; WKC.z1 = 1; }
            WKC.hoverIdx = -1;
            draw();
          } else if (e.touches.length === 1 && pan) {
            var tx = e.touches[0].clientX;
            if (Math.abs(tx - pan.x) > 5) pan.moved = true;
            if (pan.moved) {
              e.preventDefault();
              var r = cv.getBoundingClientRect();
              var pw = Math.max(1, r.width - 78);
              var span = pan.z1 - pan.z0;
              var n0 = Math.max(0, Math.min(1 - span, pan.z0 - ((tx - pan.x) / pw) * span));
              WKC.z0 = n0; WKC.z1 = n0 + span;
              WKC.hoverIdx = -1;
              draw();
            }
          } else if (e.touches.length === 1 && !pan) {
            pickAt(e.touches[0].clientX);
          }
        }, { passive: false });
        cv.addEventListener('touchend', function () { pinch = null; pan = null; });
        cv.addEventListener('mousemove', function (e) { pickAt(e.clientX); });
        cv.addEventListener('mouseleave', function () { WKC.hoverIdx = -1; draw(); });
        cv.addEventListener('wheel', function (e) {
          if (e.ctrlKey || e.metaKey || Math.abs(e.deltaY) > 0) {
            e.preventDefault();
            zoomBy(fracOf(e.clientX), e.deltaY < 0 ? 1.25 : 0.8);
          }
        }, { passive: false });
      }
      window.addEventListener('resize', draw);
      draw();
    }

    var ts = Date.now();
    Promise.all([
      fetch('data/weekly-apt.json?t=' + ts).then(function (r) { return r.json(); }),
      fetch('data/auction_data.json?t=' + ts).then(function (r) { return r.json(); })
    ]).then(function (res) {
      var wk = res[0], auc = res[1];
      if (!wk || !Array.isArray(wk.weeks)) return;
      WKC.weeks = wk.weeks.slice().sort(function (a, b) { return a.baseDate < b.baseDate ? -1 : 1; });
      WKC.loanMap = buildLoanMap(auc);
      renderShell();
    }).catch(function () {});
  };
})();
