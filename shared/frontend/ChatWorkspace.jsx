import React,{useCallback,useMemo,useState} from 'react';
import {useChat,fetchServerSentEvents} from '@tanstack/ai-react';
import {McpAppHost} from './McpAppHost.jsx';
import './style.css';
export {ReuseInspector} from './ReuseInspector.jsx';

// Headless: communication and state only. Every app draws its own screen.
export function useWorkspace({endpoint,example=''}){
  const override = new URLSearchParams(window.location.search).get('agent');
  endpoint = override === 'b' ? 'http://127.0.0.1:8002' : override === 'a' ? 'http://127.0.0.1:8001' : endpoint;
  const [input,setInput]=useState(example),[events,setEvents]=useState([]),[payload,setPayload]=useState(null),[extra,setExtra]=useState(null),[runKey,setRunKey]=useState(0),[notice,setNotice]=useState('');
  const log=useCallback((tech,text)=>setEvents(prev=>[...prev,{tech,text,time:new Date().toLocaleTimeString('ja-JP',{hour12:false})}].slice(-100)),[]);
  const [threadId] = useState(() => crypto.randomUUID());
  const connection = useMemo(() => fetchServerSentEvents(endpoint+'/api/chat'), [endpoint]);
  const {messages,sendMessage,isLoading,stop,interrupts,resumeInterruptsUnsafe}=useChat({
    connection, threadId,
    onChunk(event) {
      if(event.type==='CUSTOM' && event.name==='mcp') {
        setPayload(event.value);
        log('MCP', 'tools/list → tools/call search_documents 完了');
      } else if(event.type==='CUSTOM' && event.name==='mcp_ui') {
        setExtra(event.value);
        log('MCP', 'tools/list → tools/call '+event.value.tool+' 完了');
      } else if(event.type==='CUSTOM' && event.name==='agent') {
        log('MAF', String(event.value));
      } else if(event.type==='STEP_STARTED'||event.type==='STEP_FINISHED') {
        log('MAF / AG-UI', event.type+': '+event.stepName);
      } else if(event.type==='RUN_FINISHED'&&event.outcome?.type==='interrupt') {
        log('AG-UI','RUN_FINISHED（interrupt：再開待ち）');
      } else if(event.type!=='TEXT_MESSAGE_CONTENT') {
        log('AG-UI',event.type);
      }
    },
    onError(error) {setNotice(String(error));}
  });
  function send(text){if(!text.trim()||isLoading)return false;setEvents([]);setPayload(null);setExtra(null);setNotice('');setRunKey(k=>k+1);void Promise.resolve(sendMessage(text)).catch(e=>setNotice(String(e)));return true}
  function submit(e){e.preventDefault();if(send(input))setInput('')}
  // A paused Workflow arrives as an AG-UI interrupt; resume answers it with the AG-UI resume array.
  // (resumeInterruptsUnsafe: these interrupts come from MAF, not TanStack's own interrupt definitions.)
  const interrupt=interrupts?.[0]??null;
  function resume(payload){if(!interrupt||isLoading)return false;setNotice('');log('AG-UI','resume → '+interrupt.reason);void resumeInterruptsUnsafe([{interruptId:interrupt.id,status:'resolved',payload}]).catch(e=>setNotice(String(e)));return true}
  const steps=events.filter(e=>e.text.startsWith('STEP_STARTED: ')).map(e=>e.text.slice(14));
  const last=messages.filter(m=>m.role==='assistant').at(-1);
  const answer=last?.parts?.filter(p=>p.type==='text').map(p=>p.content).join('')??'';
  return {endpoint,override,example,input,setInput,events,steps,payload,extra,notice,log,messages,isLoading,stop,send,submit,answer,runKey,interrupt,resume};
}

export function SearchView({ws,empty='実行後、共通検索UIが表示されます。'}){return ws.payload?<McpAppHost key={'search-'+ws.runKey} endpoint={ws.endpoint} payload={ws.payload} log={ws.log}/>:<p className="ws-empty">{empty}</p>}
export function ExtraView({ws}){return ws.extra?<McpAppHost key={'extra-'+ws.runKey} endpoint={ws.endpoint} payload={ws.extra} log={ws.log}/>:null}
