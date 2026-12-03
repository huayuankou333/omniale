#!/usr/bin/env node
// Content-only scorer. Does not inspect HTML, call a model, or use a network.
import fs from 'node:fs';
import path from 'node:path';
import {fileURLToPath} from 'node:url';
import {taskMatch, VERSION} from './vendor/typed-normalization.mjs';
import {matchesAcceptedAnswer, isValidModelAnswer} from './vendor/answer-normalization.mjs';

const HERE=path.dirname(fileURLToPath(import.meta.url));
const KEY=JSON.parse(fs.readFileSync(path.join(HERE,'answer-key.json'),'utf8'));
const arg=name=>{const i=process.argv.indexOf(name);return i<0?null:process.argv[i+1];};
const stamp=s=>{
  if(typeof s!=='string')return null;
  const m=/^(\d{1,3}):([0-5]\d)$/.exec(s.trim());
  return m?60*Number(m[1])+Number(m[2]):null;
};

export function grade(data, policy='omni_v1'){
  if(!['omni_v1','official_typed_exact','official_reference_exact'].includes(policy))throw Error('Unknown scoring policy');
  if(data?.case_id!==KEY.case_id||!Array.isArray(data.answers))throw Error('Wrong case_id or missing answers array');
  const expected=new Map(KEY.items.map(q=>[q.question_id,q]));
  const supplied=new Map();
  for(const row of data.answers){
    if(!expected.has(row.question_id))throw Error(`Unknown question_id: ${row.question_id}`);
    if(supplied.has(row.question_id))throw Error(`Duplicate question_id: ${row.question_id}`);
    if(row.work_id!==expected.get(row.question_id).work_id)throw Error(`Incorrect work_id: ${row.question_id}`);
    if(row.answer!==null&&row.answer!==undefined&&typeof row.answer!=='string')throw Error(`Answer must be a string or null: ${row.question_id}`);
    supplied.set(row.question_id,row);
  }
  const rows=KEY.items.map(q=>{
    const answer=supplied.get(q.question_id)?.answer??null;
    const valid=answer!==null&&isValidModelAnswer(answer);
    const ctx={...q,full_question:q.original_question};
    const refs=q.answers.filter(x=>typeof x==='string'&&x.trim());
    const typed=!!valid&&(q.kind==='mcq' ? refs.includes(answer.trim().toUpperCase()) : refs.some(ref=>taskMatch(answer,ref,ctx)));
    const reference=!!valid&&(q.kind==='mcq' ? refs.includes(answer.trim().toUpperCase()) : refs.some(ref=>matchesAcceptedAnswer(answer,ref,{fullQuestion:q.original_question})));
    let accepted=policy==='official_reference_exact'?reference:typed;
    let toleranceApplied=false;
    if(policy==='omni_v1'&&!accepted&&q.timestamp_tolerance_seconds!==null){
      const seconds=stamp(answer);
      if(seconds!==null&&refs.some(ref=>stamp(ref)!==null&&Math.abs(seconds-stamp(ref))<=q.timestamp_tolerance_seconds)){
        accepted=true;toleranceApplied=true;
      }
    }
    return {question_id:q.question_id,work_id:q.work_id,source_question_id:q.source_question_id,answer,accepted_answers:refs,missing:answer===null,passed:accepted,points:accepted?q.points:0,official_typed_passed:typed,timestamp_tolerance_applied:toleranceApplied};
  });
  return {case_id:KEY.case_id,policy,dataset_revision:KEY.dataset_revision,normalizer_version:VERSION,expected_questions:KEY.items.length,submitted_rows:supplied.size,missing:rows.filter(x=>x.missing).length,passed:rows.filter(x=>x.passed).length,score:rows.reduce((s,x)=>s+x.points,0),maximum:100,delivery_accepted:null,new_model_calls:0,rows};
}

if(process.argv[1]&&path.resolve(process.argv[1])===fileURLToPath(import.meta.url)){
  const input=arg('--submission');
  if(!input){console.error('Usage: node grade_content.mjs --submission /path/to/submission/answers.json --policy omni_v1 --out report.json');process.exit(2);}
  const result=grade(JSON.parse(fs.readFileSync(input,'utf8')),arg('--policy')??'omni_v1');
  const output=arg('--out');
  if(output)fs.writeFileSync(output,JSON.stringify(result,null,2)+'\n');
  const {rows,...summary}=result;console.log(JSON.stringify(summary,null,2));
}
