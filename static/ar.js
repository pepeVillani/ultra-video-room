const DEFAULTS={"cappello-di-natale": {"anchor": 10, "scale": 1.18, "x": 0.0, "y": -0.26, "rx": 0, "ry": 0, "rz": 0}, "cappello-da-elfo": {"anchor": 10, "scale": 1.18, "x": 0.0, "y": -0.26, "rx": 0, "ry": 0, "rz": 0}, "ciuffo-pop": {"anchor": 10, "scale": 1.15, "x": 0.0, "y": -0.13, "rx": 0, "ry": 0, "rz": 0}, "coroncina-di-agrifoglio": {"anchor": 10, "scale": 1.18, "x": 0.0, "y": 0.0, "rx": 0, "ry": 0, "rz": 0}, "orecchie-da-cervo": {"anchor": 10, "scale": 1.25, "x": 0.0, "y": -0.22, "rx": 0, "ry": 0, "rz": 0}, "occhiali-enormi-buffi": {"anchor": 168, "scale": 1.12, "x": 0.0, "y": 0.04, "rx": 0, "ry": 0, "rz": 0}, "sopracciglia-xxl": {"anchor": 168, "scale": 0.94, "x": 0.0, "y": -0.15, "rx": 0, "ry": 0, "rz": 0}, "baffi-e-naso-da-coniglio": {"anchor": 1, "scale": 1.15, "x": 0.0, "y": 0.0, "rx": 0, "ry": 0, "rz": 0}, "barba-lunghissima": {"anchor": 152, "scale": 0.95, "x": 0.0, "y": -0.05, "rx": 0, "ry": 0, "rz": 0}, "guance-a-cuore": {"anchor": 1, "scale": 1.05, "x": 0.0, "y": 0.06, "rx": 0, "ry": 0, "rz": 0}, "orecchini-a-pallina": {"anchor": 1, "scale": 1.25, "x": 0.0, "y": 0.22, "rx": 0, "ry": 0, "rz": 0}};
export async function setupAR(raw,id,key,lite=false,options={}){
 const source=document.createElement('video');source.muted=true;source.playsInline=true;source.srcObject=raw;await source.play();
 const ratio=Math.min(1,(lite?640:1280)/Math.max(source.videoWidth,source.videoHeight));
 const w=Math.max(2,Math.round(source.videoWidth*ratio/2)*2),h=Math.max(2,Math.round(source.videoHeight*ratio/2)*2);
 const fps=lite?15:25, faceCount=options.variant?1:3;
 const input=Object.assign(document.createElement('canvas'),{width:w,height:h});const inputCtx=input.getContext('2d');
 const debug=options.debug||new URLSearchParams(location.search).get('ardebug')==='1';
 const canvases=(lite||options.variant?[0]:[0,1]).map(()=>Object.assign(document.createElement('canvas'),{width:w,height:h}));const contexts=canvases.map(c=>c.getContext('2d'));
 let model,THREE,loader,views=[],effect='none',generation=0,faces=[],last=-1,lastDetect=0;
 const presets=DEFAULTS;
 const calibration=options.calibration||await fetch('/api/calibration?v='+Date.now(),{cache:'no-store'}).then(r=>{if(!r.ok)throw Error(r.status);return r.json()}).catch(e=>{console.error('[AR] calibration.json no disponible',e);return {}});
 console.info('[AR] calibración cargada',calibration,'modo',lite?'LOW / soft':'HIGH / soft + flat');
 if(!options.manual){let busy=false;setInterval(async()=>{if(busy)return;busy=true;try{const r=await fetch('/api/calibration',{cache:'no-store'});if(r.ok){const next=await r.json();for(const k of Object.keys(calibration))delete calibration[k];Object.assign(calibration,next)}}catch(e){console.warn('Calibration refresh',e)}finally{busy=false}},3000)}
 const variant=i=>options.variant||(i?'flat':'soft');
 const settings=(i,name)=>({...presets[name],...calibration[variant(i)]?.[name]});

 async function load(name){const g=++generation;for(const v of views){for(const obj of v.objects)v.scene.remove(obj);v.objects=[];if(v.asset){v.asset.traverse(o=>{if(o.isMesh){o.geometry.dispose();for(const m of [].concat(o.material))m.dispose()}});v.asset=null}}if(name==='none'||!loader)return;
 await Promise.all(views.map(async(v,i)=>{try{const asset=await loader.loadAsync(`/assets/models/${variant(i)}/${name}.fbx${name==='barba-lunghissima'?'?v=29':''}`);if(g!==generation){asset.traverse(o=>{if(o.isMesh){o.geometry.dispose();for(const m of [].concat(o.material))m.dispose()}});return;}const bounds=new THREE.Box3().setFromObject(asset,true),size=bounds.getSize(new THREE.Vector3()),center=bounds.getCenter(new THREE.Vector3());if(!size.x)throw Error('Modelo vacío');const normalized=new THREE.Group();const centered=new THREE.Group();centered.add(asset);centered.position.copy(center).multiplyScalar(-1);normalized.add(centered);normalized.scale.setScalar(1/size.x);normalized.updateMatrixWorld(true);v.bounds=new THREE.Box3().setFromObject(normalized,true);v.asset=normalized;for(let j=0;j<faceCount;j++){const obj=new THREE.Group();obj.add(normalized.clone(true));obj.visible=false;v.scene.add(obj);v.objects.push(obj)}}catch(e){console.error('FBX',name,e)}}));}
 async function poll(){try{const r=await fetch('/effects?key='+encodeURIComponent(key),{cache:'no-store'});if(r.ok){const next=(await r.json())[id]||'none';if(next!==effect){effect=next;await load(effect)}}}catch(e){console.warn(e)}}
 (async()=>{try{THREE=await import('three');const {FBXLoader}=await import('three/addons/loaders/FBXLoader.js');loader=new FBXLoader();views=canvases.map(()=>{const renderer=new THREE.WebGLRenderer({alpha:true,antialias:!lite,preserveDrawingBuffer:false,powerPreference:lite?'low-power':'high-performance'});renderer.setPixelRatio(1);renderer.setSize(w,h);renderer.setClearColor(0,0);const scene=new THREE.Scene(),camera=new THREE.OrthographicCamera(-w/2,w/2,h/2,-h/2,.1,10000);camera.position.z=2000;scene.add(new THREE.HemisphereLight(0xffffff,0x777777,2.2));const light=new THREE.DirectionalLight(0xffffff,2);light.position.set(-1,2,3);scene.add(light);return {renderer,scene,camera,objects:[]}});const {FaceLandmarker,FilesetResolver}=await import('https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.21/+esm');const files=await FilesetResolver.forVisionTasks('https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.21/wasm');model=await FaceLandmarker.createFromOptions(files,{baseOptions:{modelAssetPath:'https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task'},runningMode:'VIDEO',numFaces:faceCount,outputFacialTransformationMatrixes:true});await load(effect);console.info('IA 3D lista')}catch(e){console.error('IA 3D no disponible',e);(document.querySelector('#status')||document.body).title='IA 3D no disponible: '+e.message}})();
 if(!options.manual){poll();setInterval(poll,700);}
 let lastFrame=-Infinity;
 function frame(now){requestAnimationFrame(frame);if(now-lastFrame<1000/fps-2)return;lastFrame=now;inputCtx.drawImage(source,0,0,w,h);if(model&&effect!=='none'&&source.currentTime!==last&&now-lastDetect>(lite?150:80)){last=source.currentTime;lastDetect=now;try{const r=model.detectForVideo(input,now);faces=r.faceLandmarks.map((f,i)=>({f,m:r.facialTransformationMatrixes[i]?.data}))}catch(e){faces=[]}}if(effect==='none')faces=[];
 contexts.forEach((ctx,i)=>{ctx.drawImage(input,0,0,w,h);const v=views[i];if(!v||effect==='none'||!faces.length)return;v.objects.forEach((obj,j)=>{const face=faces[j],p=settings(i,effect);obj.visible=!!(face&&p);if(!obj.visible)return;const f=face.f,a=f[234],b=f[454],anchor=f[p.anchor];
 const width=Math.hypot((b.x-a.x)*w,(b.y-a.y)*h,(b.z-a.z)*w);
 const pose=new THREE.Quaternion();
 if(face.m?.length===16){
   const matrix=new THREE.Matrix4().set(...face.m);
   const rotation=new THREE.Matrix4().extractRotation(matrix);
   pose.setFromRotationMatrix(rotation).normalize();
   // Correct reversed horizontal head rotation, preserving pitch and roll.
   const angles = new THREE.Euler().setFromQuaternion(pose, 'YXZ');
   angles.y = -angles.y;
   pose.setFromEuler(angles).normalize();
 }else{
   const le=f[33],re=f[263];
   pose.setFromAxisAngle(new THREE.Vector3(0,0,1),-Math.atan2((re.y-le.y)*h,(re.x-le.x)*w));
 }
 // Explicit URL mode overrides saved per-accessory settings for testing.
 const mode=new URLSearchParams(location.search).get('arrot');
 const angles=new THREE.Euler().setFromQuaternion(pose,'YXZ');
 const enabled=(axis)=>mode==='fixed'?false:mode==='full'?true:mode==='noz'?axis!=='Z':(p['follow'+axis]??(axis!=='Z'));
 if(!enabled('X')) angles.x=0;
 if(!enabled('Y')) angles.y=0;
 if(!enabled('Z')) angles.z=0;
 pose.setFromEuler(angles).normalize();
 const correction=new THREE.Quaternion().setFromEuler(new THREE.Euler(p.rx*Math.PI/180,p.ry*Math.PI/180,p.rz*Math.PI/180,'ZYX'));
 const offset=new THREE.Vector3(p.x*width,-p.y*width,(p.z||0)*width).applyQuaternion(pose);
 obj.position.set(anchor.x*w-w/2,h/2-anchor.y*h,0).add(offset);
 obj.quaternion.copy(pose).multiply(correction);
 obj.scale.setScalar(width*p.scale);

});v.renderer.render(v.scene,v.camera);ctx.drawImage(v.renderer.domElement,0,0,w,h);if(debug){for(const {f} of faces){for(const k of [10,33,263,1,152,234,454]){ctx.fillStyle='#00ff00';ctx.beginPath();ctx.arc(f[k].x*w,f[k].y*h,3,0,Math.PI*2);ctx.fill();}const a=f[settings(i,effect).anchor];ctx.strokeStyle='#ff00ff';ctx.strokeRect(a.x*w-5,a.y*h-5,10,10);}}});}
 inputCtx.drawImage(source,0,0,w,h);contexts.forEach(c=>c.drawImage(input,0,0,w,h));requestAnimationFrame(frame);const stream=canvases[0].captureStream(fps);raw.getAudioTracks().forEach(t=>stream.addTrack(t));return {setEffect:async(name)=>{if(effect===name&&!options.manual)return;if(effect===name&&!options.variant)return;effect=name;await load(name)},stream,preview:lite?new MediaStream(stream.getVideoTracks()):canvases[1].captureStream(fps)};
}
