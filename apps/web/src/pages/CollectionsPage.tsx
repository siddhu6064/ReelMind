import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import {
  DndContext, DragOverlay, DragStartEvent, DragEndEvent,
  closestCenter, useDraggable, useDroppable, type UniqueIdentifier,
} from '@dnd-kit/core'
import { FolderOpen, Plus, Trash2, Sparkles, Tag, X, Info } from 'lucide-react'
import { collectionsApi, notesApi } from '@/lib/api'
import { track } from '@/lib/analytics'
import { cn, formatDate } from '@/lib/utils'
import type { Collection, NoteListItem } from '@reelmind/shared'

const FREE_LIMIT = 3

function DraggableNoteChip({ note }: { note: NoteListItem }) {
  const { attributes, listeners, setNodeRef, isDragging } = useDraggable({ id: note.id })
  return (
    <div ref={setNodeRef} {...attributes} {...listeners}
      className={cn('flex items-center gap-2 px-3 py-2 bg-white border border-slate-200 rounded-xl cursor-grab text-sm text-slate-700 hover:border-brand-300 transition-colors select-none', isDragging && 'opacity-30')}>
      <span className="text-slate-400 text-xs">⠿</span>
      <span className="truncate max-w-[200px]">{note.title}</span>
    </div>
  )
}

function DroppableCollectionCard({ collection, isOver, onClick, onDelete }: {
  collection: Collection; isOver: boolean; onClick: () => void; onDelete: (id: string) => void
}) {
  const { setNodeRef } = useDroppable({ id: collection.id })
  return (
    <div ref={setNodeRef} onClick={onClick}
      className={cn('relative bg-white border rounded-2xl p-5 cursor-pointer hover:shadow-sm transition-all group', isOver ? 'border-brand-400 bg-brand-50 shadow-md' : 'border-slate-100 hover:border-brand-200')}>
      {isOver && (
        <div className="absolute inset-0 rounded-2xl border-2 border-dashed border-brand-400 pointer-events-none flex items-center justify-center">
          <span className="text-xs font-bold text-brand-600 bg-white px-3 py-1 rounded-full">Drop to add note</span>
        </div>
      )}
      <div className="flex items-start justify-between">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2 mb-1">
            <span className="text-xl">{collection.emoji ?? '📁'}</span>
            <h3 className="font-display font-bold text-slate-900 truncate">{collection.name}</h3>
            {collection.is_smart_collection && (
              <span className="inline-flex items-center gap-1 px-2 py-0.5 bg-purple-50 text-purple-700 text-[10px] font-bold rounded-full border border-purple-100">
                <Sparkles size={9} /> Smart
              </span>
            )}
          </div>
          {collection.description && <p className="text-sm text-slate-500 truncate mb-2">{collection.description}</p>}
          {collection.is_smart_collection && collection.smart_rules?.tag && (
            <span className="inline-flex items-center gap-1 text-[11px] text-purple-600 bg-purple-50 px-2 py-0.5 rounded-full">
              <Tag size={9} /> auto-add: #{collection.smart_rules.tag}
            </span>
          )}
        </div>
        <button onClick={(e) => { e.stopPropagation(); onDelete(collection.id) }}
          className="opacity-0 group-hover:opacity-100 p-1.5 rounded-lg text-slate-400 hover:text-red-500 hover:bg-red-50 transition-all">
          <Trash2 size={14} />
        </button>
      </div>
      <div className="mt-3 pt-3 border-t border-slate-50 flex items-center gap-3 text-xs text-slate-400">
        <span>{collection.note_ids?.length ?? 0} note{(collection.note_ids?.length ?? 0) !== 1 ? 's' : ''}</span>
        <span>·</span><span>{formatDate(collection.created_at)}</span>
      </div>
    </div>
  )
}

export default function CollectionsPage() {
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const [showCreate, setShowCreate] = useState(false)
  const [newName, setNewName] = useState('')
  const [newDesc, setNewDesc] = useState('')
  const [isSmart, setIsSmart] = useState(false)
  const [smartTag, setSmartTag] = useState('')
  const [activeNoteId, setActiveNoteId] = useState<UniqueIdentifier | null>(null)
  const [overId, setOverId] = useState<UniqueIdentifier | null>(null)

  const { data: colData, isLoading } = useQuery({ queryKey: ['collections'], queryFn: () => collectionsApi.list() })
  const { data: noteData } = useQuery({ queryKey: ['notes', 1, '', 'newest'], queryFn: () => notesApi.list({ page: 1, page_size: 50 }) })
  const collections = colData?.collections ?? []
  const notes = noteData?.notes ?? []
  const atLimit = collections.length >= FREE_LIMIT

  const createMutation = useMutation({
    mutationFn: () => collectionsApi.create({ name: newName, description: newDesc, is_smart_collection: isSmart, smart_rules: isSmart && smartTag ? { tag: smartTag.toLowerCase().trim() } : undefined }),
    onSuccess: () => { queryClient.invalidateQueries({ queryKey: ['collections'] }); track.collectionCreated(); setShowCreate(false); setNewName(''); setNewDesc(''); setIsSmart(false); setSmartTag('') },
  })
  const deleteMutation = useMutation({
    mutationFn: (id: string) => collectionsApi.delete(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['collections'] }),
  })
  const addNoteMutation = useMutation({
    mutationFn: ({ colId, noteId }: { colId: string; noteId: string }) => collectionsApi.addNote(colId, noteId),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['collections'] }),
  })

  const handleDragStart = (e: DragStartEvent) => setActiveNoteId(e.active.id)
  const handleDragOver = ({ over }: any) => setOverId(over ? over.id : null)
  const handleDragEnd = (e: DragEndEvent) => {
    setActiveNoteId(null); setOverId(null)
    if (!e.over) return
    const noteId = String(e.active.id)
    const colId = String(e.over.id)
    if (collections.some(c => c.id === colId)) addNoteMutation.mutate({ colId, noteId })
  }

  const draggedNote = notes.find(n => n.id === activeNoteId)

  return (
    <DndContext collisionDetection={closestCenter} onDragStart={handleDragStart} onDragOver={handleDragOver} onDragEnd={handleDragEnd}>
      <div className="max-w-4xl mx-auto px-6 py-8">
        <div className="flex items-center justify-between mb-2">
          <h1 className="font-display font-extrabold text-2xl text-slate-900 flex items-center gap-2"><FolderOpen size={22} className="text-brand-600" /> Collections</h1>
          <button onClick={() => { if (atLimit) { alert('Upgrade to Pro for unlimited collections.'); return } setShowCreate(true) }}
            className={cn('flex items-center gap-1.5 px-4 py-2 text-sm font-medium rounded-xl transition-colors', atLimit ? 'bg-slate-100 text-slate-400 cursor-not-allowed' : 'bg-brand-600 text-white hover:bg-brand-700')}>
            <Plus size={15} /> New collection
          </button>
        </div>
        <p className="text-sm text-slate-400 mb-6">{collections.length} / {FREE_LIMIT} free collections</p>

        {notes.length > 0 && collections.length > 0 && (
          <div className="flex items-center gap-2 bg-blue-50 border border-blue-100 rounded-xl px-4 py-3 mb-6 text-sm text-blue-700">
            <Info size={14} className="flex-shrink-0" />
            Drag any note below onto a collection card to add it instantly.
          </div>
        )}

        {showCreate && (
          <div className="bg-white border-2 border-brand-200 rounded-2xl p-5 mb-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="font-display font-bold text-base text-slate-900">New collection</h3>
              <button onClick={() => setShowCreate(false)} className="text-slate-400 hover:text-slate-600"><X size={16} /></button>
            </div>
            <div className="space-y-3">
              <input value={newName} onChange={e => setNewName(e.target.value)} placeholder="Collection name *" className="w-full px-4 py-2.5 text-sm border border-slate-200 rounded-xl focus:outline-none focus:border-brand-400" />
              <input value={newDesc} onChange={e => setNewDesc(e.target.value)} placeholder="Description (optional)" className="w-full px-4 py-2.5 text-sm border border-slate-200 rounded-xl focus:outline-none focus:border-brand-400" />

              <div className="flex items-center gap-3 p-3 bg-purple-50 border border-purple-100 rounded-xl">
                <Sparkles size={15} className="text-purple-600 flex-shrink-0" />
                <div className="flex-1">
                  <label className="flex items-center justify-between cursor-pointer">
                    <span className="text-sm font-medium text-purple-900">Smart collection</span>
                    <div onClick={() => setIsSmart(v => !v)} className={cn('w-10 h-5 rounded-full transition-colors cursor-pointer relative', isSmart ? 'bg-purple-600' : 'bg-slate-200')}>
                      <div className={cn('absolute top-0.5 w-4 h-4 rounded-full bg-white transition-transform', isSmart ? 'translate-x-5' : 'translate-x-0.5')} />
                    </div>
                  </label>
                  <p className="text-xs text-purple-600 mt-0.5">Auto-add notes that match a tag</p>
                </div>
              </div>

              {isSmart && (
                <div className="flex items-center gap-2">
                  <Tag size={14} className="text-purple-500 flex-shrink-0" />
                  <input value={smartTag} onChange={e => setSmartTag(e.target.value)} placeholder="Tag to match (e.g. productivity)" className="flex-1 px-3 py-2 text-sm border border-purple-200 rounded-xl focus:outline-none focus:border-purple-400 bg-purple-50" />
                </div>
              )}

              <div className="flex gap-3 pt-1">
                <button onClick={() => setShowCreate(false)} className="flex-1 py-2.5 text-sm text-slate-600 border border-slate-200 rounded-xl hover:bg-slate-50">Cancel</button>
                <button onClick={() => createMutation.mutate()} disabled={!newName.trim() || createMutation.isPending || (isSmart && !smartTag.trim())} className="flex-1 py-2.5 text-sm font-medium bg-brand-600 text-white rounded-xl hover:bg-brand-700 disabled:opacity-50">
                  {createMutation.isPending ? 'Creating…' : 'Create collection'}
                </button>
              </div>
            </div>
          </div>
        )}

        {isLoading ? (
          <div className="grid grid-cols-2 gap-4">{Array.from({length:4}).map((_,i)=><div key={i} className="h-36 bg-slate-100 rounded-2xl animate-pulse"/>)}</div>
        ) : collections.length === 0 ? (
          <div className="text-center py-16">
            <FolderOpen size={40} className="mx-auto text-slate-200 mb-4"/>
            <h3 className="font-display font-bold text-lg text-slate-700 mb-2">No collections yet</h3>
            <p className="text-sm text-slate-400 mb-6">Create a collection to organise your notes by topic.</p>
            <button onClick={() => setShowCreate(true)} className="px-4 py-2 bg-brand-600 text-white text-sm font-medium rounded-xl hover:bg-brand-700">Create first collection</button>
          </div>
        ) : (
          <div className="grid grid-cols-2 gap-4 mb-10">
            {collections.map(col => (
              <DroppableCollectionCard key={col.id} collection={col} isOver={overId === col.id}
                onClick={() => navigate(`/collections/${col.id}`)}
                onDelete={id => deleteMutation.mutate(id)}/>
            ))}
          </div>
        )}

        {notes.length > 0 && collections.length > 0 && (
          <div className="border-t border-slate-100 pt-6">
            <p className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-3">Drag a note onto a collection</p>
            <div className="flex flex-wrap gap-2">
              {notes.slice(0,20).map(note => <DraggableNoteChip key={note.id} note={note}/>)}
            </div>
          </div>
        )}
      </div>

      <DragOverlay>
        {draggedNote && (
          <div className="px-3 py-2 bg-white border-2 border-brand-400 rounded-xl shadow-xl text-sm text-slate-700 cursor-grabbing max-w-[240px] truncate">
            {draggedNote.title}
          </div>
        )}
      </DragOverlay>
    </DndContext>
  )
}
