import { useRef, useState, useEffect } from 'react'
import { View, Text, ScrollView, Pressable, StyleSheet, Linking, Alert, ActivityIndicator, Share, TextInput } from 'react-native'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useLocalSearchParams, useRouter } from 'expo-router'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { Ionicons } from '@expo/vector-icons'
import * as Haptics from 'expo-haptics'
import { notesApi, api } from '@/lib/api'
import { track } from '@/lib/analytics'
import ChatBottomSheet, { type ChatBottomSheetRef } from '@/components/ChatBottomSheet'
import VideoEmbed from '@/components/VideoEmbed'
import ErrorBoundary from '@/components/ErrorBoundary'

const PC: Record<string,string> = {youtube:'#ff0000',instagram:'#e1306c',tiktok:'#000',twitter:'#1da1f2',facebook:'#1877f2',unknown:'#64748b'}
function tsUrl(url:string,platform:string,secs:number){
  if(platform==='youtube'){const m=url.match(/[?&]v=([A-Za-z0-9_-]{11})/);if(m)return`https://youtu.be/${m[1]}?t=${secs}`}
  return url
}
function Sec({title,expanded,onToggle,count,children}:{title:string;expanded:boolean;onToggle:()=>void;count?:number;children:React.ReactNode}){
  return(
    <View style={cs.wrap}>
      <Pressable style={cs.hdr} onPress={onToggle}>
        <Text style={cs.ttl}>{title}</Text>
        {count!=null&&<Text style={cs.cnt}>{count}</Text>}
        <Ionicons name={expanded?'chevron-up':'chevron-down'} size={16} color="#94a3b8"/>
      </Pressable>
      {expanded&&<View style={cs.body}>{children}</View>}
    </View>
  )
}
const cs=StyleSheet.create({wrap:{backgroundColor:'#fff',borderRadius:20,marginBottom:12,borderWidth:1,borderColor:'#f1f5f9',overflow:'hidden'},hdr:{flexDirection:'row',alignItems:'center',padding:16,gap:8},ttl:{fontFamily:'Syne-Bold',fontSize:13,color:'#0f172a',flex:1,textTransform:'uppercase',letterSpacing:0.5},cnt:{fontFamily:'DM-Sans',fontSize:12,color:'#94a3b8'},body:{paddingHorizontal:16,paddingBottom:16}})

export default function NoteDetailScreen(){
  const{id}=useLocalSearchParams<{id:string}>()
  const router=useRouter()
  const qc=useQueryClient()
  const chatRef=useRef<ChatBottomSheetRef>(null)
  const[exp,setExp]=useState<Record<string,boolean>>({keyPoints:true,actionItems:true,quotes:false})
  const[editMode,setEditMode]=useState(false)
  const[editTitle,setEditTitle]=useState('')
  const[editTags,setEditTags]=useState('')
  const[editNotes,setEditNotes]=useState('')

  const{data:note,isLoading,error}=useQuery({queryKey:['note',id],queryFn:()=>notesApi.get(id!),enabled:!!id})

  useEffect(()=>{
    if(note){
      track.noteOpened(note.id,note.platform)
      setEditTitle(note.title)
      setEditTags(note.tags.join(', '))
      setEditNotes(note.user_notes??'')
    }
  },[note?.id])

  const updateMut=useMutation({
    mutationFn:(d:Record<string,unknown>)=>notesApi.update(id!,d),
    onSuccess:()=>{qc.invalidateQueries({queryKey:['note',id]});qc.invalidateQueries({queryKey:['notes']});setEditMode(false);Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success);track.noteEdited('title')},
    onError:(e:Error)=>Alert.alert('Save failed',e.message),
  })
  const delMut=useMutation({mutationFn:()=>notesApi.delete(id!),onSuccess:()=>{qc.invalidateQueries({queryKey:['notes']});router.back()}})


  const handleNotionExport = async () => {
    if (!note) return
    track.exportTriggered('notion')
    try {
      await api.post(`/notion/export/${id}`, {})
      Alert.alert('Pushed to Notion', 'Your note is now in your Notion workspace.')
    } catch (e: unknown) {
      const msg = e instanceof Error ? e.message : 'Connect Notion in settings first.'
      Alert.alert('Notion export failed', msg)
    }
  }

  const handleShare=async()=>{if(!note)return;track.exportTriggered('share');try{await Share.share({title:note.title,message:`${note.title}\n\nTL;DR: ${note.tldr}\n\n${note.source_url}`})}catch{}}
  const handleMarkdown=async()=>{
    if(!note)return;track.exportTriggered('markdown')
    const md=[`# ${note.title}`,'',`> ${note.tldr}`,'','## Key Points',...note.key_points.map(k=>`- [${k.timestamp}] ${k.text}`),'','## Action Items',...note.action_items.map(a=>`- [${a.completed?'x':' '}] ${a.text}`),'',`Source: ${note.source_url}`].join('\n')
    await Share.share({message:md,title:`${note.title}.md`})
  }
  const handleDelete=()=>Alert.alert('Delete note?',`"${note?.title.slice(0,50)}" will be permanently deleted.`,[{text:'Cancel',style:'cancel'},{text:'Delete',style:'destructive',onPress:()=>delMut.mutate()}])

  if(isLoading)return<SafeAreaView style={s.safe}><ActivityIndicator color="#4538d1" style={{marginTop:40}}/></SafeAreaView>
  if(error||!note)return<SafeAreaView style={s.safe}><View style={s.errBox}><Text style={s.errText}>Note not found</Text><Pressable onPress={()=>router.back()} style={s.backBtn}><Text style={s.backBtnText}>← Back</Text></Pressable></View></SafeAreaView>

  const pc=PC[note.platform]??'#64748b'

  return(
    <SafeAreaView style={s.safe} edges={['top']}>
      <ErrorBoundary name="note-detail">
        <View style={s.topbar}>
          <Pressable onPress={()=>router.back()} style={s.iconBtn} hitSlop={12}><Ionicons name="arrow-back" size={20} color="#334155"/></Pressable>
          <View style={s.topActs}>
            {editMode?(<>
              <Pressable style={[s.iconBtn,{backgroundColor:'#eef2ff'}]} onPress={()=>updateMut.mutate({title:editTitle.trim(),tags:editTags.split(',').map(t=>t.trim()).filter(Boolean),user_notes:editNotes})}>
                {updateMut.isPending?<ActivityIndicator size="small" color="#4538d1"/>:<Ionicons name="checkmark" size={18} color="#4538d1"/>}
              </Pressable>
              <Pressable style={s.iconBtn} onPress={()=>setEditMode(false)}><Ionicons name="close" size={18} color="#64748b"/></Pressable>
            </>):(<>
              <Pressable style={s.iconBtn} onPress={()=>setEditMode(true)} hitSlop={12}><Ionicons name="create-outline" size={18} color="#64748b"/></Pressable>
              <Pressable style={s.iconBtn} onPress={handleShare} hitSlop={12}><Ionicons name="share-outline" size={18} color="#64748b"/></Pressable>
              <Pressable style={s.iconBtn} onPress={handleDelete} hitSlop={12}><Ionicons name="trash-outline" size={18} color="#ef4444"/></Pressable>
            </>)}
          </View>
        </View>

        <ScrollView style={s.scroll} contentContainerStyle={s.content} showsVerticalScrollIndicator={false}>
          {editMode
            ?<TextInput style={s.titleInput} value={editTitle} onChangeText={setEditTitle} multiline placeholder="Title…" placeholderTextColor="#94a3b8"/>
            :<Text style={s.title}>{note.title}</Text>
          }
          <View style={s.meta}>
            <View style={[s.platBadge,{backgroundColor:pc}]}><Text style={s.platText}>{note.platform}</Text></View>
            {note.duration_formatted&&<Text style={s.metaTxt}>{note.duration_formatted}</Text>}
            <Pressable onPress={()=>Linking.openURL(note.source_url)} style={s.srcLink}><Ionicons name="open-outline" size={13} color="#4538d1"/><Text style={s.srcTxt}>Watch</Text></Pressable>
          </View>

          {/* Video embed */}
          <View style={{marginBottom:16}}>
            <VideoEmbed sourceUrl={note.source_url} platform={note.platform} thumbnailUrl={note.thumbnail_url} title={note.title}/>
          </View>

          <View style={s.tldr}><Text style={s.tldrLbl}>TL;DR</Text><Text style={s.tldrTxt}>{note.tldr}</Text></View>

          <Sec title="Key Points" expanded={exp['keyPoints']??true} onToggle={()=>setExp(e=>({...e,keyPoints:!e['keyPoints']}))} count={note.key_points.length}>
            {note.key_points.map((kp,i)=>(
              <Pressable key={i} onPress={()=>{Haptics.selectionAsync();Linking.openURL(tsUrl(note.source_url,note.platform,kp.timestamp_seconds))}} style={s.kp}>
                <View style={s.tsBadge}><Text style={s.tsText}>{kp.timestamp}</Text></View>
                <Text style={s.kpText}>{kp.text}</Text>
              </Pressable>
            ))}
            <Text style={s.hint}>Tap a timestamp to jump to that moment</Text>
          </Sec>

          {note.action_items.length>0&&(
            <Sec title="Action Items" expanded={exp['actionItems']??true} onToggle={()=>setExp(e=>({...e,actionItems:!e['actionItems']}))} count={note.action_items.length}>
              {note.action_items.map((ai,i)=>(
                <View key={i} style={s.ai}><View style={s.checkbox}>{ai.completed&&<Ionicons name="checkmark" size={12} color="#4538d1"/>}</View><Text style={[s.aiText,ai.completed&&s.aiDone]}>{ai.text}</Text></View>
              ))}
            </Sec>
          )}

          {note.quotes.length>0&&(
            <Sec title="Quotes" expanded={exp['quotes']??false} onToggle={()=>setExp(e=>({...e,quotes:!e['quotes']}))} count={note.quotes.length}>
              {note.quotes.map((q,i)=>(
                <View key={i} style={s.quote}><View style={s.qBar}/><View style={{flex:1}}><Text style={s.qText}>"{q.text}"</Text>{(q.speaker||q.timestamp)&&<Text style={s.qMeta}>{q.speaker?`— ${q.speaker}`:''}{q.timestamp?` [${q.timestamp}]`:''}</Text>}</View></View>
              ))}
            </Sec>
          )}

          <View style={s.field}>
            <Text style={s.fieldLbl}>Tags</Text>
            {editMode
              ?<TextInput style={s.fieldInput} value={editTags} onChangeText={setEditTags} placeholder="ai, productivity…" placeholderTextColor="#94a3b8"/>
              :<View style={s.tags}>{note.tags.map(t=><View key={t} style={s.tag}><Text style={s.tagText}>{t}</Text></View>)}</View>
            }
          </View>

          <View style={s.field}>
            <Text style={s.fieldLbl}>My notes</Text>
            {editMode
              ?<TextInput style={[s.fieldInput,{minHeight:80}]} value={editNotes} onChangeText={setEditNotes} placeholder="Add personal notes…" placeholderTextColor="#94a3b8" multiline/>
              :<Text style={s.notesText}>{note.user_notes||'Tap edit to add your own notes.'}</Text>
            }
          </View>

          {!editMode&&<>
            <Pressable style={s.exportBtn} onPress={handleMarkdown}>
              <Ionicons name="download-outline" size={16} color="#4538d1"/>
              <Text style={s.exportText}>Export as Markdown</Text>
            </Pressable>
            <Pressable style={s.exportBtn} onPress={handleNotionExport}>
              <Ionicons name="logo-notion" size={16} color="#4538d1"/>
              <Text style={s.exportText}>Push to Notion</Text>
            </Pressable>
            <Pressable style={s.chatBtn} onPress={()=>{Haptics.impactAsync(Haptics.ImpactFeedbackStyle.Light);chatRef.current?.open()}}>
              <Ionicons name="sparkles" size={18} color="#fff"/>
              <Text style={s.chatBtnText}>Ask AI about this note</Text>
            </Pressable>
          </>}
        </ScrollView>
        <ChatBottomSheet ref={chatRef} noteId={id!} noteTitle={note.title}/>
      </ErrorBoundary>
    </SafeAreaView>
  )
}

const s=StyleSheet.create({
  safe:{flex:1,backgroundColor:'#f8fafc'},errBox:{flex:1,alignItems:'center',justifyContent:'center',padding:24},errText:{fontFamily:'DM-Sans',fontSize:16,color:'#64748b',marginBottom:12},
  backBtn:{paddingHorizontal:16,paddingVertical:10,borderRadius:12,backgroundColor:'#f1f5f9'},backBtnText:{fontFamily:'DM-Sans-Medium',fontSize:14,color:'#4538d1'},
  topbar:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',paddingHorizontal:20,paddingVertical:12},
  topActs:{flexDirection:'row',gap:6},iconBtn:{width:36,height:36,borderRadius:10,backgroundColor:'#f1f5f9',alignItems:'center',justifyContent:'center'},
  scroll:{flex:1},content:{padding:20,paddingBottom:40},
  title:{fontFamily:'Syne-ExtraBold',fontSize:22,color:'#0f172a',lineHeight:28,marginBottom:10},
  titleInput:{fontFamily:'Syne-Bold',fontSize:20,color:'#0f172a',backgroundColor:'#fff',borderWidth:1.5,borderColor:'#c7d2fe',borderRadius:14,padding:14,marginBottom:10,minHeight:60},
  meta:{flexDirection:'row',alignItems:'center',gap:8,marginBottom:16,flexWrap:'wrap'},
  platBadge:{paddingHorizontal:10,paddingVertical:4,borderRadius:100},platText:{fontFamily:'DM-Sans-Medium',fontSize:11,color:'#fff',textTransform:'capitalize'},
  metaTxt:{fontFamily:'DM-Sans',fontSize:12,color:'#64748b'},srcLink:{flexDirection:'row',alignItems:'center',gap:4},srcTxt:{fontFamily:'DM-Sans-Medium',fontSize:12,color:'#4538d1'},
  tldr:{backgroundColor:'#eef2ff',borderRadius:20,padding:16,marginBottom:12},tldrLbl:{fontFamily:'Syne-Bold',fontSize:12,color:'#4538d1',textTransform:'uppercase',letterSpacing:0.5,marginBottom:8},tldrTxt:{fontFamily:'DM-Sans',fontSize:15,color:'#1e293b',lineHeight:22},
  kp:{flexDirection:'row',alignItems:'flex-start',gap:10,marginBottom:10},tsBadge:{backgroundColor:'#eef2ff',paddingHorizontal:8,paddingVertical:3,borderRadius:8,flexShrink:0,marginTop:2},tsText:{fontFamily:'DM-Sans-Medium',fontSize:11,color:'#4538d1'},kpText:{fontFamily:'DM-Sans',fontSize:14,color:'#334155',lineHeight:20,flex:1},hint:{fontFamily:'DM-Sans',fontSize:11,color:'#94a3b8',marginTop:4},
  ai:{flexDirection:'row',alignItems:'flex-start',gap:10,marginBottom:8},checkbox:{width:18,height:18,borderRadius:5,borderWidth:1.5,borderColor:'#4538d1',alignItems:'center',justifyContent:'center',marginTop:2},aiText:{fontFamily:'DM-Sans',fontSize:14,color:'#334155',lineHeight:20,flex:1},aiDone:{textDecorationLine:'line-through',color:'#94a3b8'},
  quote:{flexDirection:'row',gap:10,marginBottom:12},qBar:{width:3,borderRadius:2,backgroundColor:'#c7d2fe',flexShrink:0},qText:{fontFamily:'DM-Sans',fontSize:14,color:'#334155',lineHeight:20,fontStyle:'italic'},qMeta:{fontFamily:'DM-Sans',fontSize:12,color:'#94a3b8',marginTop:4},
  field:{marginBottom:12},fieldLbl:{fontFamily:'Syne-Bold',fontSize:12,color:'#4538d1',textTransform:'uppercase',letterSpacing:0.5,marginBottom:8},fieldInput:{backgroundColor:'#fff',borderWidth:1.5,borderColor:'#e2e8f0',borderRadius:14,paddingHorizontal:14,paddingVertical:10,fontFamily:'DM-Sans',fontSize:14,color:'#0f172a'},
  tags:{flexDirection:'row',flexWrap:'wrap',gap:8},tag:{backgroundColor:'#eef2ff',paddingHorizontal:12,paddingVertical:5,borderRadius:100},tagText:{fontFamily:'DM-Sans-Medium',fontSize:12,color:'#4538d1'},
  notesText:{fontFamily:'DM-Sans',fontSize:14,color:'#94a3b8',lineHeight:20},
  exportBtn:{flexDirection:'row',alignItems:'center',justifyContent:'center',gap:8,paddingVertical:13,borderRadius:16,borderWidth:1,borderColor:'#e0e7ff',backgroundColor:'#eef2ff',marginBottom:10},exportText:{fontFamily:'DM-Sans-Medium',fontSize:14,color:'#4538d1'},
  chatBtn:{flexDirection:'row',alignItems:'center',justifyContent:'center',gap:8,backgroundColor:'#4538d1',borderRadius:18,paddingVertical:16},chatBtnText:{fontFamily:'Syne-Bold',fontSize:15,color:'#fff'},
})
