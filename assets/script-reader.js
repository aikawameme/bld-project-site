/* ボイスドラマ台本リーダー: 文字サイズ・ト書き表示切替 */
(function(){
  var reader=document.getElementById('script-reader');
  if(!reader)return;
  document.querySelectorAll('[data-script-size]').forEach(function(btn){
    btn.addEventListener('click',function(){
      document.querySelectorAll('[data-script-size]').forEach(function(b){
        b.classList.toggle('active',b===btn);
      });
      reader.setAttribute('data-size',btn.getAttribute('data-script-size'));
    });
  });
  var toggle=document.getElementById('script-directions');
  if(toggle)toggle.addEventListener('change',function(){
    reader.classList.toggle('hide-directions',!toggle.checked);
  });
})();

/* 自分の役ハイライト: 役一覧から選ぶと、その役のセリフが光る（端末に保存） */
(function(){
  var KEY='bld-my-role';
  var saved=null;
  try{saved=localStorage.getItem(KEY);}catch(e){}
  function apply(name){
    document.querySelectorAll('[data-my-role]').forEach(function(btn){
      var on=btn.getAttribute('data-my-role')===name;
      btn.classList.toggle('active',on);
      btn.setAttribute('aria-pressed',on?'true':'false');
      btn.textContent=on?'自分の役（解除）':'自分の役にする';
      var card=btn.closest('[data-cast]');
      if(card)card.classList.toggle('mine',on);
    });
    document.querySelectorAll('[data-speaker]').forEach(function(line){
      line.classList.toggle('my-line',!!name&&line.getAttribute('data-speaker')===name);
    });
    document.body.classList.toggle('has-my-role',!!name);
  }
  document.querySelectorAll('[data-my-role]').forEach(function(btn){
    btn.addEventListener('click',function(){
      var name=btn.getAttribute('data-my-role');
      saved=(saved===name)?null:name;
      try{
        if(saved)localStorage.setItem(KEY,saved);
        else localStorage.removeItem(KEY);
      }catch(e){}
      apply(saved);
    });
  });
  apply(saved);
})();
