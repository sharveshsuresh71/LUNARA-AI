import test from "node:test";
import assert from "node:assert/strict";
import { chunkPages, retrieve, quoteIsSupported, findQuote, spreadSample } from "../lib/text.js";
import { validateQuizQuestions, validateSummary } from "../lib/validation.js";

const pages=["Photosynthesis is the process by which green plants use sunlight to produce food. Chlorophyll absorbs light energy.","Cellular respiration releases energy from glucose. Mitochondria are the main site of aerobic respiration in cells."];
test("chunking preserves page references",()=>{const c=chunkPages(pages,55,8);assert.ok(c.length>2);assert.equal(c[0].page,1);assert.equal(c.at(-1).page,2)});
test("chunking ignores empty pages",()=>assert.deepEqual(chunkPages(["","   ","Useful content here."],100),[{page:3,text:"Useful content here."}]));
test("retrieval ranks relevant passages",()=>{const c=chunkPages(pages);assert.equal(retrieve(c,"mitochondria aerobic respiration energy",2)[0].page,2)});
test("quotes must exist in source",()=>{const s="Plants use sunlight to produce food.";assert.equal(quoteIsSupported("use sunlight to produce food",s),true);assert.equal(quoteIsSupported("Plants use moonlight to produce food",s),false);assert.equal(quoteIsSupported("short",s),false)});
test("findQuote returns original page",()=>{const c=chunkPages(pages);assert.equal(findQuote("Chlorophyll absorbs light energy.",c)?.page,1);assert.equal(findQuote("not in source",c),null)});
test("spread sampling respects its budget",()=>{const c=Array.from({length:100},(_,i)=>({page:i+1,text:"x".repeat(1000)}));const s=spreadSample(c,10000);assert.ok(s.length<=10&&s.length>1)});
test("quiz validation rejects fabricated evidence and malformed choices",()=>{const c=chunkPages(pages);const q={question:"What do plants use?",options:["Sunlight","Moonlight","Sound","Plastic"],answer_index:0,explanation:"The passage says sunlight is used.",source_quote:"use sunlight to produce food"};assert.equal(validateQuizQuestions([q,{...q,source_quote:"fabricated"},{...q,options:["A","A","B","C"]}],c).length,1)});
test("quiz validation requires a valid answer index",()=>{const c=chunkPages(pages);const q={question:"Q?",options:["A","B","C","D"],answer_index:4,explanation:"Explanation",source_quote:"use sunlight to produce food"};assert.equal(validateQuizQuestions([q],c).length,0)});
test("summary validation requires five takeaways",()=>{const s={overview:"Overview",key_takeaways:["1","2","3","4","5","6"],concepts:[],definitions:[],revision_notes:[]};assert.equal(validateSummary(s).key_takeaways.length,5);assert.equal(validateSummary({...s,key_takeaways:["1"]}),null)});
