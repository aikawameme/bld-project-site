/* バックボーン: 「全て見る」→ 警告ポップアップ → 黒塗り解除 */
(function(){
  var box=document.querySelector('[data-backbone]');
  if(!box)return;
  var btn=box.querySelector('[data-reveal]');
  var dialog=document.querySelector('[data-warn]');
  function reveal(){
    box.classList.add('revealed');
    btn.textContent='隠す';
  }
  function hide(){
    box.classList.remove('revealed');
    btn.textContent='全て見る';
  }
  btn.addEventListener('click',function(){
    if(box.classList.contains('revealed')){hide();return;}
    if(dialog&&typeof dialog.showModal==='function'){dialog.showModal();}
    else{reveal();}
  });
  if(dialog){
    dialog.querySelector('[data-warn-cancel]').addEventListener('click',function(){dialog.close();});
    dialog.querySelector('[data-warn-open]').addEventListener('click',function(){
      dialog.close();reveal();
    });
    dialog.addEventListener('click',function(e){
      if(e.target===dialog)dialog.close();
    });
  }
})();
