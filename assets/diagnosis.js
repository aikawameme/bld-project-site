// キャラクター診断
// 6軸（作戦・元気・人情・単独・シンプル・ルール）を各2問で測り、
// 26人全員との類似度%から「似ている」「反対」「お似合い」を出す。
(function () {
  "use strict";
  var data = window.BLD_DIAGNOSIS;
  var app = document.getElementById("diagnosis-app");
  if (!data || !app) return;

  // 質問は傾向が読めないよう、軸の順番を混ぜてある
  // axis: 0=作戦 1=元気 2=人情 3=単独 4=シンプル 5=ルール
  var QUESTIONS = [
    { axis: 2, q: "兄弟分が大きな借金を抱えて追い込まれている。", choices: [
      ["自分が損しても助ける。それが筋だ", 2],
      ["できる範囲で手を貸す", 1],
      ["条件次第。返済の当てを聞く", -1],
      ["自業自得。関わればこちらも沈む", -2]] },
    { axis: 5, q: "掟を破れば得をする場面。どうする？", choices: [
      ["掟は守る。それが信用になる", 2],
      ["基本は守る。よほどの事情があれば別", 1],
      ["バレなければ、自分の判断で破る", -1],
      ["掟より自分の流儀が優先", -2]] },
    { axis: 1, q: "仕事が一段落した夜。どう過ごす？", choices: [
      ["仲間を集めて飲み明かす", 2],
      ["誰かと馴染みの店へ行く", 1],
      ["家で静かに一杯やる", -1],
      ["誰にも会わず、一人で過ごす", -2]] },
    { axis: 0, q: "他所の組が、こちらのシマで勝手な真似をしている。どうする？", choices: [
      ["先に仕掛けて、格の違いを見せつける", 2],
      ["牽制の一手を打って、様子を見る", 1],
      ["向こうの出方を待ってから動く", -1],
      ["揉め事は避けて、距離を取る", -2]] },
    { axis: 4, q: "勝負で勝つために大事なのは？", choices: [
      ["圧倒的な力と勢い", 2],
      ["実力に、少しの工夫", 1],
      ["相手の弱みを突く読み", -1],
      ["勝つ前から勝敗を決めておく布石", -2]] },
    { axis: 3, q: "理想の生き方は？", choices: [
      ["一匹狼。誰にも縛られない", 2],
      ["少人数で、役割がはっきりした関係", 1],
      ["気の合う仲間とつるんで生きる", -1],
      ["大きな組織の中で、居場所を持って生きる", -2]] },
    { axis: 5, q: "組の方針と、自分の考えが真っ向からぶつかった。", choices: [
      ["方針に従って収める", 2],
      ["妥協点を探す", 1],
      ["自分の考えは曲げないが、争いは避ける", -1],
      ["一人になっても自分のやり方を通す", -2]] },
    { axis: 1, q: "初対面の相手と向き合うとき、自分は？", choices: [
      ["自分から話しかけて場を回す", 2],
      ["割とよく喋る方だ", 1],
      ["聞き役に回り、相手を見極める", -1],
      ["必要なこと以外は喋らない", -2]] },
    { axis: 3, q: "厄介ごとに巻き込まれた。まずどうする？", choices: [
      ["自分一人で片付ける", 2],
      ["自分で考えてから、必要なら頼る", 1],
      ["まず仲間に相談する", -1],
      ["仲間に任せて、自分は支える", -2]] },
    { axis: 0, q: "危険だが大きなシノギの話が転がり込んできた。失敗すれば大損。", choices: [
      ["即決で乗る。度胸が資本だ", 2],
      ["条件と逃げ道を整えてから乗る", 1],
      ["確実な小さいシノギを選ぶ", -1],
      ["見送る。無事に生き残ることが勝ちだ", -2]] },
    { axis: 2, q: "大金が手に入った。何に使う？", choices: [
      ["世話になった人や仲間に還元する", 2],
      ["みんなで楽しむことに使う", 1],
      ["自分の将来のために貯める・投資する", -1],
      ["次の計画を進める資金にする", -2]] },
    { axis: 4, q: "揉め事を収めるなら、どちらのやり方？", choices: [
      ["正面から乗り込んで話をつける", 2],
      ["できるだけ素直に、ただし落とし所は用意する", 1],
      ["根回しをしてから表に出す", -1],
      ["裏で手を回して、気づかれないうちに終わらせる", -2]] }
  ];

  var answers = new Array(QUESTIONS.length).fill(null);
  var current = 0;

  function esc(s) {
    return String(s).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function renderQuestion() {
    var item = QUESTIONS[current];
    var html = '<div class="diag-progress">質問 ' + (current + 1) + ' / ' + QUESTIONS.length + '</div>';
    html += '<div class="diag-bar"><span style="width:' + Math.round(current / QUESTIONS.length * 100) + '%"></span></div>';
    html += '<p class="diag-q">' + esc(item.q) + '</p><div class="diag-choices">';
    item.choices.forEach(function (choice, i) {
      html += '<button type="button" class="diag-choice" data-choice="' + i + '">' + esc(choice[0]) + '</button>';
    });
    html += '</div>';
    if (current > 0) {
      html += '<p class="diag-back"><button type="button" class="diag-back-btn">← 前の質問に戻る</button></p>';
    }
    app.innerHTML = html;
    app.querySelectorAll(".diag-choice").forEach(function (btn) {
      btn.addEventListener("click", function () {
        answers[current] = item.choices[Number(btn.dataset.choice)][1];
        current += 1;
        if (current >= QUESTIONS.length) renderResult();
        else renderQuestion();
      });
    });
    var back = app.querySelector(".diag-back-btn");
    if (back) back.addEventListener("click", function () { current -= 1; renderQuestion(); });
  }

  function userScores() {
    var sums = [0, 0, 0, 0, 0, 0], counts = [0, 0, 0, 0, 0, 0];
    QUESTIONS.forEach(function (item, i) {
      sums[item.axis] += answers[i];
      counts[item.axis] += 1;
    });
    return sums.map(function (s, i) { return s / counts[i]; });
  }

  function similarity(a, b) {
    var d = 0;
    for (var i = 0; i < 6; i++) d += Math.abs(a[i] - b[i]);
    return Math.round(100 * (1 - d / 24));
  }

  // お似合い: 作戦と元気は差2が理想（補い合う）、人情とルールは差0が理想（揉めない）、
  // 単独とシンプルは差1が理想（適度な刺激）
  var COMPAT_IDEAL = [2, 2, 0, 1, 1, 0];
  function compatibility(a, b) {
    var penalty = 0, max = 0;
    for (var i = 0; i < 6; i++) {
      var diff = Math.abs(a[i] - b[i]);
      penalty += Math.abs(diff - COMPAT_IDEAL[i]);
      max += Math.max(COMPAT_IDEAL[i], 4 - COMPAT_IDEAL[i]);
    }
    return Math.round(100 * (1 - penalty / max));
  }

  function resultCard(label, char, percent, note) {
    return '<div class="diag-card" style="--tc:' + esc(char.color) + '">'
      + '<p class="diag-label">' + esc(label) + '</p>'
      + '<p class="diag-percent">' + percent + '<small>%</small></p>'
      + '<p class="diag-name"><a href="characters/' + esc(char.slug) + '.html">' + esc(char.name_ja) + '</a></p>'
      + '<p class="diag-meta">' + esc(char.team) + ' ／ ' + esc(char.epithet) + '</p>'
      + '<p class="diag-mbti">予測MBTI：' + esc(char.mbti) + '</p>'
      + '<p class="diag-note">' + esc(note) + '</p></div>';
  }

  function renderResult() {
    var mine = userScores();
    var scored = data.characters.map(function (char) {
      return {
        char: char,
        sim: similarity(mine, char.scores),
        compat: compatibility(mine, char.scores)
      };
    });
    var bySim = scored.slice().sort(function (a, b) { return b.sim - a.sim; });
    var similar = bySim[0];
    var opposite = bySim[bySim.length - 1];
    var byCompat = scored
      .filter(function (s) { return s.char.slug !== similar.char.slug; })
      .sort(function (a, b) { return b.compat - a.compat; });
    var partner = byCompat[0];

    app.innerHTML = '<p class="diag-q">診断結果</p><div class="diag-results">'
      + resultCard("似ているキャラクター", similar.char, similar.sim, "価値観と生き方が一番近い存在です。")
      + resultCard("お似合いのキャラクター", partner.char, partner.compat, "違いが補い合い、一緒にいると噛み合う相手です。")
      + resultCard("反対のキャラクター", opposite.char, opposite.sim, "生き方が真逆の存在です。分かり合うのは難しいかもしれません。")
      + '</div>'
      + '<p class="diag-back"><button type="button" class="diag-restart">もう一度診断する</button></p>';
    app.querySelector(".diag-restart").addEventListener("click", function () {
      answers = new Array(QUESTIONS.length).fill(null);
      current = 0;
      renderQuestion();
    });
  }

  renderQuestion();
})();
