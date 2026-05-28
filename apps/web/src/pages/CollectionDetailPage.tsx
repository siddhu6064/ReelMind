import { useParams, useNavigate } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { ArrowLeft, FolderOpen } from 'lucide-react'
import { collectionsApi, notesApi } from '@/lib/api'
import NoteCard from '@/components/notes/NoteCard'
import type { NoteListItem } from '@reelmind/shared'

export default function CollectionDetailPage() {
  const { id } = useParams<{ id: string }>()
  const navigate = useNavigate()

  const { data: collection, isLoading: loadingCol } = useQuery({
    queryKey: ['collection', id],
    queryFn: () => collectionsApi.get(id!),
    enabled: !!id,
  })

  // Fetch each note in the collection
  const { data: notesData, isLoading: loadingNotes } = useQuery({
    queryKey: ['notes'],
    queryFn: () => notesApi.list({ page_size: 100 }),
  })

  const collectionNotes = (notesData?.notes ?? []).filter(
    (n): n is NoteListItem => !!collection?.note_ids.includes(n.id)
  )

  if (loadingCol) {
    return (
      <div className="p-8 max-w-4xl mx-auto animate-pulse space-y-4">
        <div className="h-7 bg-slate-100 rounded-xl w-48" />
        <div className="grid grid-cols-3 gap-4">
          {Array.from({ length: 3 }).map((_, i) => (
            <div key={i} className="h-48 bg-slate-100 rounded-2xl" />
          ))}
        </div>
      </div>
    )
  }

  if (!collection) {
    return (
      <div className="p-8 text-center">
        <p className="text-slate-500">Collection not found.</p>
        <button onClick={() => navigate('/collections')} className="mt-2 text-brand-600 text-sm hover:underline">
          Back to collections
        </button>
      </div>
    )
  }

  return (
    <div className="max-w-4xl mx-auto px-6 py-8">
      <button
        onClick={() => navigate('/collections')}
        className="flex items-center gap-1.5 text-sm text-slate-500 hover:text-slate-900 mb-5 transition-colors"
      >
        <ArrowLeft size={15} /> Collections
      </button>

      <div className="flex items-center gap-3 mb-6">
        <span className="text-3xl">{collection.emoji ?? '📁'}</span>
        <div>
          <h1 className="font-display font-extrabold text-2xl text-slate-900">{collection.name}</h1>
          {collection.description && (
            <p className="text-sm text-slate-500 mt-0.5">{collection.description}</p>
          )}
        </div>
        <span className="ml-auto text-sm text-slate-400">
          {collection.note_ids.length} note{collection.note_ids.length !== 1 ? 's' : ''}
        </span>
      </div>

      {collectionNotes.length > 0 ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {collectionNotes.map((note) => (
            <NoteCard key={note.id} note={note} />
          ))}
        </div>
      ) : (
        <div className="text-center py-16 border-2 border-dashed border-slate-200 rounded-2xl">
          <FolderOpen size={28} className="mx-auto text-slate-300 mb-3" />
          <p className="text-sm text-slate-400">
            {collection.note_ids.length === 0
              ? 'No notes in this collection yet'
              : 'Loading notes…'}
          </p>
        </div>
      )}
    </div>
  )
}
