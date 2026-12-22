const {PNG}=require('pngjs');
const {projectionCheck}=require('./measure.js');
module.exports=({wish,a,proof,load,put,read,base,masks,info})=>{
 const photos={},checks={};
 for(const key of ['core','rear','core-depth','core-classes','overlay','edges','A','B','regions','mask']){
   if((key==='A'||key==='B')&&!info.variants[key].output)continue;
   const raw=load(key+'.png');
   if(['A','B','core'].includes(key))checks[key]=projectionCheck(PNG.sync.read(raw),base,masks);
   photos[key]='data:image/png;base64,'+raw.toString('base64');
 }
 const record={method:'2D frame v2. 正面与朝右侧面同幅等比，按画幅归一，不回调位置。屏幕中心不评分。侧面拟合可见前缘。轮廓覆盖率按每行最左至最右像素估计。越区面积按分区外有色像素统计。',limits:'单位为原画布毫米与平方毫米。白色装饰、投影、前景遮挡及暗色贴花可能误判。没有检测三维装配和实际声路。',postEdited:false,checks};
 put('check.json',JSON.stringify(record,null,2));
 const payload={wish,a,photos,proof,info,checks};
 const page=read('drawing/panel.html').toString().replace('/*PLATE*/',()=>read('drawing/plate.js').toString()).replace('/*CHECK*/',()=>read('drawing/measure.js').toString()).replace('/*UI*/',()=>read('drawing/ui.js').toString()).replace('/*PAYLOAD*/null',()=>JSON.stringify(payload).replace(/</g,'\\u003c'));
 put('index.html',page);
};
