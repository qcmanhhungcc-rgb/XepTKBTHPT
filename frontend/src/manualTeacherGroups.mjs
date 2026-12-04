import {matchesSearch} from './search.mjs';
export function manualTeacherGroups(teachers, subjects, departments, mode, query='') {
  const refs=mode==='department'?departments:subjects;
  const field=mode==='department'?'department_id':'subject_id';
  const groups=new Map();
  for(const teacher of teachers){
    const ref=refs.find(r=>String(r.id)===String(teacher[field]));
    const key=mode==='flat'?'all':ref?String(ref.id):'unassigned';
    const label=mode==='flat'?'':ref?.name||(mode==='department'?'Chưa thuộc tổ':'Chưa khai báo môn');
    if(!matchesSearch(query,teacher.name,teacher.short_name,teacher.code,label))continue;
    if(!groups.has(key))groups.set(key,{key,label,teachers:[]});
    groups.get(key).teachers.push(teacher);
  }
  const coll=new Intl.Collator('vi',{numeric:true,sensitivity:'base'});
  return [...groups.values()].sort((a,b)=>a.key==='unassigned'?1:b.key==='unassigned'?-1:coll.compare(a.label,b.label));
}
