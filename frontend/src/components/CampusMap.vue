<script setup lang="ts">
import { matchesSchoolPoi } from '../schoolLocation'
import { onMounted, onBeforeUnmount, ref, watch, nextTick } from 'vue'
const props = defineProps<{address:string; name:string; schoolSearch?:boolean; city?:string}>()
const element=ref<HTMLElement|null>(null), message=ref('正在加载地图…'), results=ref<any[]>([]), category=ref('餐饮服务'), busy=ref(false)
const categories=['餐饮服务','住宿服务','购物服务','体育休闲服务','医疗保健服务','风景名胜','公交车站']
let map:any=null, center:any=null, alive=true, generation=0
const g=window as any
let loader:Promise<any>|null=null
async function sdk() {
 if(g.AMap)return g.AMap
 if(!loader)loader=(async()=>{const response=await fetch('/api/map/config');if(!response.ok)throw new Error('地图服务尚未配置');const data=await response.json();g._AMapSecurityConfig={serviceHost:location.origin+'/_AMapService'};return await new Promise((resolve,reject)=>{const s=document.createElement('script');const timer=setTimeout(()=>reject(new Error('地图加载超时')),15000);g.onGaokaoMapReady=()=>{clearTimeout(timer);resolve(g.AMap)};s.onerror=()=>{clearTimeout(timer);reject(new Error('地图加载失败'))};s.src='https://webapi.amap.com/maps?v=2.0&key='+encodeURIComponent(data.key)+'&callback=onGaokaoMapReady&plugin=AMap.Geocoder,AMap.PlaceSearch';document.head.appendChild(s)})})()
 return loader
}
async function locate(){const current=++generation;results.value=[];center=null;message.value='正在查找校区位置…';try{const A=await sdk();await nextTick();if(!alive||current!==generation||!element.value)return;if(!map)map=new A.Map(element.value,{zoom:15,resizeEnable:true});const finish=(location:any)=>{if(!alive||current!==generation)return;if(!location){message.value='未能确认学校位置，请使用地图导航入口';return}center=location;map.clearMap();map.setZoomAndCenter(15,center);map.add(new A.Marker({position:center,title:props.name}));message.value='';search()};if(props.schoolSearch){new A.PlaceSearch({city:props.city||'',citylimit:!!props.city,pageSize:20}).search(props.name,(status:string,result:any)=>{const exact=(result.poiList?.pois||[]).find((p:any)=>matchesSchoolPoi(props.name,p));finish(status==='complete'?exact?.location:null)})}else new A.Geocoder().getLocation(props.address,(status:string,result:any)=>finish(status==='complete'?result.geocodes?.[0]?.location:null))}catch{if(alive&&current===generation)message.value='地图暂时无法加载，请使用导航入口'}}
function search(){if(!center||!g.AMap)return;const current=generation;busy.value=true;results.value=[];const A=g.AMap;new A.PlaceSearch({type:category.value,pageSize:10,pageIndex:1,extensions:'base'}).searchNearBy('',center,3000,(status:string,result:any)=>{if(!alive||current!==generation)return;busy.value=false;if(status==='complete'&&Array.isArray(result.poiList?.pois))results.value=result.poiList.pois.slice(0,10)})}
watch(()=>props.address,locate)
onMounted(locate)
onBeforeUnmount(()=>{alive=false;generation++;map?.destroy()})
</script>
<template><div class="campus-map-wrap"><div ref="element" class="campus-map" aria-label="校区地图"></div><p v-if="message" class="map-message" role="status">{{ message }}</p><div v-else class="map-nearby"><label>周边 3 公里 <select v-model="category" @change="search"><option v-for="item in categories" :key="item">{{ item }}</option></select></label><p v-if="busy">正在查询周边地点…</p><p v-else-if="!results.length">当前类别暂无可展示的查询结果。</p><ul v-else><li v-for="item in results" :key="item.id"><strong>{{ item.name }}</strong><span>{{ item.address || '地址未提供' }}<template v-if="item.distance"> · 距离约 {{ item.distance }} 米</template></span></li></ul><small>最多展示 10 条高德返回的结果，距离及地点信息以地图服务为准。</small></div></div></template>
<style scoped>.campus-map-wrap{min-width:0}.campus-map{height:280px;border-radius:8px;background:#edf3fb}.map-message{padding:10px;color:#617087;font-size:12px}.map-nearby{padding-top:14px;font-size:12px;color:#617087}.map-nearby label{display:flex;gap:12px;align-items:center;font-weight:600}.map-nearby select{border:1px solid #dce4ed;border-radius:4px;padding:6px;max-width:100%}.map-nearby ul{padding:0;list-style:none;max-height:180px;overflow:auto}.map-nearby li{padding:8px 0;border-bottom:1px solid #edf0f4}.map-nearby li strong,.map-nearby li span{display:block}.map-nearby li span,.map-nearby small{font-size:10px;color:#8290a0}.map-nearby small{line-height:1.8}</style>
