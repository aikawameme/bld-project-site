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
