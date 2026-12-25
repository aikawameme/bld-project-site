/* スポイラー（バックボーン・参戦理由）: 「全て見る」→ 警告ポップアップ → 黒塗り解除 */
(function(){
  var dialog=document.querySelector('[data-warn]');
  var pending=null;
  function setRevealed(box,on){
    box.classList.toggle('revealed',on);
    box.querySelector('[data-reveal]').textContent=on?'隠す':'全て見る';
  }
  document.querySelectorAll('[data-spoiler]').forEach(function(box){
    box.querySelector('[data-reveal]').addEventListener('click',function(){
      if(box.classList.contains('revealed')){setRevealed(box,false);return;}
      pending=box;
      if(dialog&&typeof dialog.showModal==='function'){dialog.showModal();}
      else{setRevealed(box,true);}
    });
  });
  if(dialog){
    dialog.querySelector('[data-warn-cancel]').addEventListener('click',function(){dialog.close();});
    dialog.querySelector('[data-warn-open]').addEventListener('click',function(){
      dialog.close();
      if(pending)setRevealed(pending,true);
      pending=null;
    });
    dialog.addEventListener('click',function(e){
      if(e.target===dialog)dialog.close();
    });
  }
})();
