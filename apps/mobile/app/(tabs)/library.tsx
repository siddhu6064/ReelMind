import { useState, useCallback, useEffect, useRef } from 'react'
import { View, Text, TextInput, StyleSheet, ActivityIndicator, Pressable, Modal, ScrollView } from 'react-native'
import { FlashList } from '@shopify/flash-list'
import { SafeAreaView } from 'react-native-safe-area-context'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import { Ionicons } from '@expo/vector-icons'
import * as Haptics from 'expo-haptics'
import { notesApi } from '@/lib/api'
import { track } from '@/lib/analytics'
import { getCachedNotes, cacheNotes, removeNoteFromCache } from '@/lib/storage'
import NoteCard from '@/components/NoteCard'
import ErrorBoundary from '@/components/ErrorBoundary'
import type { NoteListItem } from '@reelmind/shared'

type SortKey = 'newest' | 'oldest' | 'title'
type Platform = 'youtube' | 'instagram' | 'tiktok' | 'twitter' | 'facebook' | ''

const PLATFORMS = [
  { value: '' as Platform, label: 'All' },
  { value: 'youtube' as Platform, label: 'YouTube' },
  { value: 'instagram' as Platform, label: 'Instagram' },
  { value: 'tiktok' as Platform, label: 'TikTok' },
  { value: 'twitter' as Platform, label: 'Twitter/X' },
  { value: 'facebook' as Platform, label: 'Facebook' },
]
const SORTS = [
  { value: 'newest' as SortKey, label: 'Newest' },
  { value: 'oldest' as SortKey, label: 'Oldest' },
  { value: 'title' as SortKey, label: 'Title A–Z' },
]

function SkeletonCard() {
  return <View style={sk.card}><View style={sk.thumb} /><View style={sk.body}><View style={[sk.line,{width:'80%'}]}/><View style={[sk.line,{width:'100%',height:10}]}/><View style={[sk.line,{width:'55%',height:10}]}/></View></View>
}
const sk = StyleSheet.create({
  card:{backgroundColor:'#fff',borderRadius:20,marginBottom:14,overflow:'hidden',borderWidth:1,borderColor:'#f1f5f9'},
  thumb:{aspectRatio:16/9,backgroundColor:'#f1f5f9'},
  body:{padding:14,gap:8},
  line:{height:14,backgroundColor:'#f1f5f9',borderRadius:6},
})

export default function LibraryTab() {
  const queryClient = useQueryClient()
  const [search, setSearch] = useState('')
  const [searchMode, setSearchMode] = useState<'keyword'|'semantic'>('keyword')
  const [platform, setPlatform] = useState<Platform>('')
  const [sort, setSort] = useState<SortKey>('newest')
  const [showFilter, setShowFilter] = useState(false)
  const [isOffline, setIsOffline] = useState(false)
  const [allNotes, setAllNotes] = useState<NoteListItem[]>([])
  const [cachedNotes, setCachedNotes] = useState<NoteListItem[]>([])
  const [page, setPage] = useState(1)
  const [hasMore, setHasMore] = useState(true)
  const [searchResults, setSearchResults] = useState<NoteListItem[]|null>(null)
  const [searching, setSearching] = useState(false)
  const timer = useRef<ReturnType<typeof setTimeout>|null>(null)

  useEffect(() => { getCachedNotes().then(c => { if(c) setCachedNotes(c.notes) }) }, [])

  const { isLoading, refetch, isRefetching } = useQuery({
    queryKey: ['notes', page, platform, sort],
    queryFn: () => notesApi.list({ page, page_size: 20, sort, platform: platform || undefined }),
    onSuccess: (d) => {
      if(page===1){setAllNotes(d.notes);cacheNotes(d.notes)}
      else setAllNotes(prev=>[...prev,...d.notes])
      setHasMore(page*20<d.total)
      setIsOffline(false)
    },
    onError: () => setIsOffline(true),
  })

  const deleteMutation = useMutation({
    mutationFn: (id:string) => notesApi.delete(id),
    onMutate: (id) => {
      setAllNotes(prev=>prev.filter(n=>n.id!==id))
      setSearchResults(prev=>prev?.filter(n=>n.id!==id)??null)
      removeNoteFromCache(id)
      Haptics.notificationAsync(Haptics.NotificationFeedbackType.Success)
    },
    onSettled: () => queryClient.invalidateQueries({queryKey:['notes']}),
  })

  useEffect(() => {
    if(!search.trim()){setSearchResults(null);return}
    if(timer.current) clearTimeout(timer.current)
    timer.current = setTimeout(async()=>{
      setSearching(true)
      try {
        if(searchMode==='semantic' && search.trim().length>=3){
          const res = await notesApi.semanticSearch(search.trim())
          setSearchResults(res.results)
          track.searchPerformed('semantic', res.results.length>0)
        } else {
          const filtered = allNotes.filter(n=>
            n.title.toLowerCase().includes(search.toLowerCase())||
            n.tags.some(t=>t.toLowerCase().includes(search.toLowerCase()))
          )
          setSearchResults(filtered)
          track.searchPerformed('keyword', filtered.length>0)
        }
      } catch { setSearchResults([]) }
      finally { setSearching(false) }
    }, 400)
  }, [search, searchMode, allNotes])

  const activeFilters = (platform?1:0)+(sort!=='newest'?1:0)
  const displayNotes = searchResults??(isOffline?cachedNotes:allNotes)

  return (
    <SafeAreaView style={s.safe} edges={['top']}>
      <ErrorBoundary name="library">
        <View style={s.header}>
          <Text style={s.title}>Library</Text>
          <View style={s.headerRight}>
            {isOffline&&<View style={s.offlinePill}><Ionicons name="cloud-offline-outline" size={12} color="#92400e"/><Text style={s.offlineText}>Offline</Text></View>}
            <Pressable style={[s.filterBtn,activeFilters>0&&s.filterBtnActive]} onPress={()=>setShowFilter(true)}>
              <Ionicons name="options-outline" size={16} color={activeFilters>0?'#4538d1':'#64748b'}/>
              {activeFilters>0&&<View style={s.badge}><Text style={s.badgeText}>{activeFilters}</Text></View>}
            </Pressable>
          </View>
        </View>

        <View style={s.searchRow}>
          <View style={s.searchBox}>
            <Ionicons name="search" size={15} color="#94a3b8"/>
            <TextInput style={s.searchInput} value={search} onChangeText={setSearch}
              placeholder={searchMode==='semantic'?'Ask anything…':'Search by title or tag…'}
              placeholderTextColor="#94a3b8" clearButtonMode="while-editing"/>
            {searching&&<ActivityIndicator size="small" color="#94a3b8"/>}
          </View>
          <Pressable style={[s.modeBtn,searchMode==='semantic'&&s.modeBtnOn]}
            onPress={()=>{Haptics.selectionAsync();setSearchMode(m=>m==='keyword'?'semantic':'keyword');setSearchResults(null)}}>
            <Ionicons name="sparkles" size={15} color={searchMode==='semantic'?'#4538d1':'#94a3b8'}/>
          </Pressable>
        </View>
        {searchMode==='semantic'&&<Text style={s.hint}>AI search — finds notes by meaning, not just keywords</Text>}

        {isLoading&&page===1?(
          <View style={{paddingHorizontal:20}}>{Array.from({length:4}).map((_,i)=><SkeletonCard key={i}/>)}</View>
        ):(
          <FlashList data={displayNotes}
            renderItem={({item})=><NoteCard note={item} onDelete={id=>deleteMutation.mutate(id)}/>}
            estimatedItemSize={320} keyExtractor={item=>item.id}
            contentContainerStyle={{paddingHorizontal:20,paddingBottom:20}}
            onRefresh={()=>{setPage(1);setSearchResults(null);refetch()}} refreshing={isRefetching}
            onEndReached={()=>{if(!isLoading&&hasMore&&!search)setPage(p=>p+1)}} onEndReachedThreshold={0.5}
            ListFooterComponent={isLoading&&page>1?<ActivityIndicator color="#4538d1" style={{marginVertical:16}}/>:null}
            ListEmptyComponent={
              <View style={s.empty}>
                <Text style={s.emptyEmoji}>{search?'🔍':'📚'}</Text>
                <Text style={s.emptyTitle}>{search?'No results':'Library is empty'}</Text>
                <Text style={s.emptySub}>{search?'Try different words, or tap the sparkle for AI search':'Import a video from the Import tab'}</Text>
              </View>
            }
          />
        )}

        <Modal visible={showFilter} transparent animationType="slide" onRequestClose={()=>setShowFilter(false)}>
          <Pressable style={s.overlay} onPress={()=>setShowFilter(false)}>
            <Pressable style={s.sheet} onPress={()=>{}}>
              <View style={s.handle}/>
              <Text style={s.sheetTitle}>Filter & sort</Text>
              <Text style={s.sheetLabel}>Platform</Text>
              <ScrollView horizontal showsHorizontalScrollIndicator={false} style={{marginBottom:16}}>
                <View style={{flexDirection:'row',gap:8}}>
                  {PLATFORMS.map(p=>(
                    <Pressable key={p.value} style={[s.chip,platform===p.value&&s.chipOn]}
                      onPress={()=>{setPlatform(p.value);setPage(1);Haptics.selectionAsync()}}>
                      <Text style={[s.chipText,platform===p.value&&s.chipTextOn]}>{p.label}</Text>
                    </Pressable>
                  ))}
                </View>
              </ScrollView>
              <Text style={s.sheetLabel}>Sort by</Text>
              <View style={{flexDirection:'row',flexWrap:'wrap',gap:8,marginBottom:20}}>
                {SORTS.map(so=>(
                  <Pressable key={so.value} style={[s.chip,sort===so.value&&s.chipOn]}
                    onPress={()=>{setSort(so.value);setPage(1);Haptics.selectionAsync()}}>
                    <Text style={[s.chipText,sort===so.value&&s.chipTextOn]}>{so.label}</Text>
                  </Pressable>
                ))}
              </View>
              <Pressable style={s.applyBtn} onPress={()=>setShowFilter(false)}>
                <Text style={s.applyText}>Apply</Text>
              </Pressable>
            </Pressable>
          </Pressable>
        </Modal>
      </ErrorBoundary>
    </SafeAreaView>
  )
}

const s = StyleSheet.create({
  safe:{flex:1,backgroundColor:'#f8fafc'},
  header:{flexDirection:'row',alignItems:'center',justifyContent:'space-between',paddingHorizontal:20,paddingTop:8,paddingBottom:10},
  title:{fontFamily:'Syne-ExtraBold',fontSize:26,color:'#0f172a'},
  headerRight:{flexDirection:'row',alignItems:'center',gap:8},
  offlinePill:{flexDirection:'row',alignItems:'center',gap:4,backgroundColor:'#fef3c7',paddingHorizontal:8,paddingVertical:3,borderRadius:100},
  offlineText:{fontFamily:'DM-Sans-Medium',fontSize:11,color:'#92400e'},
  filterBtn:{width:36,height:36,borderRadius:10,backgroundColor:'#f1f5f9',alignItems:'center',justifyContent:'center'},
  filterBtnActive:{backgroundColor:'#eef2ff'},
  badge:{position:'absolute',top:-3,right:-3,width:14,height:14,borderRadius:7,backgroundColor:'#4538d1',alignItems:'center',justifyContent:'center'},
  badgeText:{fontFamily:'DM-Sans-Medium',fontSize:9,color:'#fff'},
  searchRow:{flexDirection:'row',gap:8,paddingHorizontal:20,marginBottom:4},
  searchBox:{flex:1,flexDirection:'row',alignItems:'center',gap:8,backgroundColor:'#fff',borderWidth:1,borderColor:'#e2e8f0',borderRadius:14,paddingHorizontal:12,paddingVertical:9},
  searchInput:{flex:1,fontFamily:'DM-Sans',fontSize:14,color:'#0f172a'},
  modeBtn:{width:40,height:40,borderRadius:12,backgroundColor:'#f1f5f9',alignItems:'center',justifyContent:'center'},
  modeBtnOn:{backgroundColor:'#eef2ff'},
  hint:{fontFamily:'DM-Sans',fontSize:11,color:'#4538d1',paddingHorizontal:20,marginBottom:8},
  empty:{alignItems:'center',paddingTop:60,paddingHorizontal:40},
  emptyEmoji:{fontSize:40,marginBottom:12},
  emptyTitle:{fontFamily:'Syne-Bold',fontSize:18,color:'#334155',marginBottom:8,textAlign:'center'},
  emptySub:{fontFamily:'DM-Sans',fontSize:14,color:'#94a3b8',textAlign:'center',lineHeight:20},
  overlay:{flex:1,backgroundColor:'rgba(0,0,0,0.35)',justifyContent:'flex-end'},
  sheet:{backgroundColor:'#fff',borderTopLeftRadius:24,borderTopRightRadius:24,padding:20,paddingBottom:40},
  handle:{width:36,height:4,borderRadius:2,backgroundColor:'#e2e8f0',alignSelf:'center',marginBottom:16},
  sheetTitle:{fontFamily:'Syne-Bold',fontSize:17,color:'#0f172a',marginBottom:16},
  sheetLabel:{fontFamily:'DM-Sans-Medium',fontSize:12,color:'#94a3b8',textTransform:'uppercase',letterSpacing:0.6,marginBottom:8},
  chip:{paddingHorizontal:14,paddingVertical:8,borderRadius:100,backgroundColor:'#f1f5f9',borderWidth:1,borderColor:'#f1f5f9'},
  chipOn:{backgroundColor:'#eef2ff',borderColor:'#c7d2fe'},
  chipText:{fontFamily:'DM-Sans-Medium',fontSize:13,color:'#475569'},
  chipTextOn:{color:'#4538d1'},
  applyBtn:{backgroundColor:'#4538d1',borderRadius:16,paddingVertical:14,alignItems:'center',marginTop:8},
  applyText:{fontFamily:'Syne-Bold',fontSize:15,color:'#fff'},
})
