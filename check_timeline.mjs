import assert from 'node:assert/strict';
import {stageState} from './frontend/src/pages/consumer/stageState.mjs';
const auto={status:'Resolution Proposed',reviewer_id:'system:decision_engine'};
for(const [item,job,current,index,want] of [
 [auto,null,4,3,'Skipped'],[auto,null,4,4,'Current'],[auto,null,4,5,'Pending'],
 [{...auto,status:'Resolved'},null,5,5,'Complete'],
 [{...auto,reviewer_id:'staff'},null,4,3,'Complete'],
 [{status:'Human Review'},null,3,3,'Review'],
 [{status:'Escalated'},null,3,3,'Attention'],
 [{status:'AI Investigation'},{status:'Failed'},2,2,'Failed']
]) assert.equal(stageState(item,job,current,index),want);
console.log('8 timeline checks passed');
