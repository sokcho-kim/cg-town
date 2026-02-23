'use client'

import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { useRouter } from 'next/navigation'
import dynamic from 'next/dynamic'
import { useMultiplayer } from '@/hooks/useMultiplayer'
import { createClient } from '@/lib/supabase/client'
import { getEmailPrefix, NPC_POSITIONS } from '@/lib/gameConfig'
import NpcChat from '@/components/NpcChat'

// PhaserGame 컴포넌트를 dynamic import로 로드 (SSR 비활성화)
const PhaserGame = dynamic(() => import('@/components/PhaserGame'), {
  ssr: false,
  loading: () => (
    <div
      style={{
        width: '100%',
        height: '100vh',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        backgroundColor: '#ffffff',
        color: '#E8852C',
        fontSize: '18px',
      }}
    >
      사무실로 가는 중...
    </div>
  ),
})

interface NpcProfile {
  id: string
  email: string
  username: string
  status_message: string | null
}

export default function Home() {
  const router = useRouter()

  // 멀티플레이어 훅 사용
  const { remotePlayers, isConnected, sendPosition, sendStatusChat, myName, myEmailPrefix, myStatusMessage, myGridPos } = useMultiplayer()

  // NPC 프로필 + 대화 상태
  const [npcProfiles, setNpcProfiles] = useState<NpcProfile[]>([])
  const [chatNpc, setChatNpc] = useState<{ npcId: string; npcName: string } | null>(null)

  // NPC 프로필 로드
  useEffect(() => {
    async function fetchNpcs() {
      const supabase = createClient()
      const { data } = await supabase
        .from('profiles')
        .select('id, email, username, status_message')
        .eq('is_npc', true)
      if (data) setNpcProfiles(data)
    }
    fetchNpcs()
  }, [])

  // NPC를 remotePlayers 형태로 변환 + 합성
  const allPlayers = useMemo(() => {
    const npcEntries: Record<string, {
      user_info: { id: string; email: string; email_prefix: string; name: string; status_message?: string; is_npc?: boolean }
      position: { gridX: number; gridY: number; direction: string }
    }> = {}

    npcProfiles.forEach((npc, i) => {
      const emailPrefix = getEmailPrefix(npc.email)
      const pos = NPC_POSITIONS[emailPrefix] || { x: 20 + i, y: 3 }
      npcEntries[`npc_${npc.id}`] = {
        user_info: {
          id: npc.id,
          email: npc.email,
          email_prefix: emailPrefix,
          name: npc.username,
          status_message: npc.status_message || '',
          is_npc: true,
        },
        position: {
          gridX: pos.x,
          gridY: pos.y,
          direction: 'down',
        },
      }
    })

    return { ...remotePlayers, ...npcEntries }
  }, [remotePlayers, npcProfiles])

  // NPC 대화 이벤트 핸들링 (EventBus는 SSR 방지를 위해 dynamic import)
  useEffect(() => {
    let cleanup: (() => void) | undefined
    import('@/lib/EventBus').then(({ EventBus, GameEvents }) => {
      const handleNpcInteract = (data: { npcId: string; npcName: string }) => {
        setChatNpc(data)
        EventBus.emit(GameEvents.CHAT_OPEN, true)
      }
      EventBus.on(GameEvents.NPC_INTERACT, handleNpcInteract)
      cleanup = () => { EventBus.off(GameEvents.NPC_INTERACT, handleNpcInteract) }
    })
    return () => { cleanup?.() }
  }, [])

  const handleCloseChat = useCallback(() => {
    setChatNpc(null)
    import('@/lib/EventBus').then(({ EventBus, GameEvents }) => {
      EventBus.emit(GameEvents.CHAT_OPEN, false)
    })
  }, [])

  // NPC 근접 여부 추적 (채팅 입력 분기용)
  const nearbyNpcRef = useRef<{ npcId: string; npcName: string } | null>(null)
  useEffect(() => {
    let cleanup: (() => void) | undefined
    import('@/lib/EventBus').then(({ EventBus }) => {
      const handler = (data: { npcId: string; npcName: string } | null) => {
        nearbyNpcRef.current = data
      }
      EventBus.on('npc-nearby', handler)
      cleanup = () => { EventBus.off('npc-nearby', handler) }
    })
    return () => { cleanup?.() }
  }, [])

  // 상태메시지 채팅 입력
  const [chatInputOpen, setChatInputOpen] = useState(false)
  const [chatInputValue, setChatInputValue] = useState('')
  const chatInputRef = useRef<HTMLInputElement>(null)

  const openChatInput = useCallback(() => {
    setChatInputOpen(true)
    setChatInputValue('')
    import('@/lib/EventBus').then(({ EventBus, GameEvents }) => {
      EventBus.emit(GameEvents.CHAT_OPEN, true)
    })
  }, [])

  const closeChatInput = useCallback(() => {
    setChatInputOpen(false)
    setChatInputValue('')
    import('@/lib/EventBus').then(({ EventBus, GameEvents }) => {
      EventBus.emit(GameEvents.CHAT_OPEN, false)
    })
  }, [])

  // 전역 Enter 키로 채팅 입력창 열기
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key !== 'Enter') return
      // NPC 대화중이면 무시
      if (chatNpc) return
      // NPC 근처에 있으면 무시 (Phaser에서 NPC 대화 트리거)
      if (nearbyNpcRef.current) return
      // 이미 입력창이 열려있으면 무시 (input 내부에서 처리)
      if (chatInputOpen) return
      // 다른 input/textarea에 포커스가 있으면 무시
      const tag = (e.target as HTMLElement)?.tagName
      if (tag === 'INPUT' || tag === 'TEXTAREA') return

      e.preventDefault()
      openChatInput()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [chatNpc, chatInputOpen, openChatInput])

  // 로그아웃 핸들러
  const handleLogout = useCallback(async () => {
    const supabase = createClient()
    await supabase.auth.signOut()
    router.push('/auth')
  }, [router])

  // 플레이어 위치 변경 핸들러 (Phaser -> WebSocket)
  const handlePositionChange = useCallback(
    (gridX: number, gridY: number, direction: string) => {
      sendPosition(gridX, gridY, direction)
    },
    [sendPosition]
  )

  return (
    <>
      {/* 상단 우측 고정 UI: 연결 상태 + 로그아웃 */}
      <div
        style={{
          position: 'fixed',
          top: 6,
          right: 6,
          zIndex: 100,
          display: 'flex',
          alignItems: 'center',
          gap: '4px',
          flexWrap: 'wrap',
          justifyContent: 'flex-end',
          maxWidth: 'calc(100vw - 12px)',
        }}
      >
        {/* 연결 상태 표시 */}
        <div
          style={{
            padding: '3px 8px',
            borderRadius: '10px',
            fontSize: '11px',
            backgroundColor: isConnected ? 'rgba(34,197,94,0.8)' : 'rgba(239,68,68,0.8)',
            color: 'white',
            whiteSpace: 'nowrap',
          }}
        >
          {isConnected ? `온라인 (${Object.keys(remotePlayers).length + 1}명)` : '연결 중...'}
        </div>

        {/* 도감 버튼 */}
        <button
          onClick={() => router.push('/dogam')}
          style={{
            padding: '3px 8px',
            borderRadius: '10px',
            fontSize: '11px',
            backgroundColor: 'rgba(59,130,246,0.8)',
            color: 'white',
            border: 'none',
            cursor: 'pointer',
            transition: 'background-color 0.2s',
          }}
          onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = 'rgba(37,99,235,0.9)')}
          onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = 'rgba(59,130,246,0.8)')}
        >
          도감
        </button>

        {/* 로그아웃 버튼 */}
        <button
          onClick={handleLogout}
          style={{
            padding: '3px 8px',
            borderRadius: '10px',
            fontSize: '11px',
            backgroundColor: 'rgba(220,38,38,0.8)',
            color: 'white',
            border: 'none',
            cursor: 'pointer',
            transition: 'background-color 0.2s',
          }}
          onMouseEnter={(e) => (e.currentTarget.style.backgroundColor = 'rgba(185,28,28,0.9)')}
          onMouseLeave={(e) => (e.currentTarget.style.backgroundColor = 'rgba(220,38,38,0.8)')}
        >
          로그아웃
        </button>
      </div>

      {/* Phaser 게임 컴포넌트 */}
      <PhaserGame
        remotePlayers={allPlayers}
        isConnected={isConnected}
        myName={myName}
        myEmailPrefix={myEmailPrefix}
        myStatusMessage={myStatusMessage}
        myGridPos={myGridPos}
        onPositionChange={handlePositionChange}
      />

      {/* NPC 대화창 */}
      {chatNpc && (
        <NpcChat npcName={chatNpc.npcName} onClose={handleCloseChat} />
      )}

      {/* 상태메시지 채팅 입력 UI — 하단 중앙 */}
      {chatInputOpen && (
        <div
          style={{
            position: 'fixed',
            bottom: 16,
            left: '50%',
            transform: 'translateX(-50%)',
            zIndex: 300,
            display: 'flex',
            alignItems: 'center',
            gap: 8,
          }}
        >
          <input
            ref={chatInputRef}
            autoFocus
            maxLength={100}
            value={chatInputValue}
            onChange={(e) => setChatInputValue(e.target.value)}
            placeholder="메시지를 입력하세요..."
            onKeyDown={(e) => {
              if (e.key === 'Enter') {
                e.preventDefault()
                if (chatInputValue.trim()) {
                  sendStatusChat(chatInputValue.trim())
                }
                closeChatInput()
              }
              if (e.key === 'Escape') {
                e.preventDefault()
                closeChatInput()
              }
            }}
            onBlur={() => closeChatInput()}
            style={{
              width: 320,
              padding: '8px 12px',
              borderRadius: 8,
              border: '2px solid #E8852C',
              fontSize: 14,
              outline: 'none',
              backgroundColor: 'rgba(255,255,255,0.95)',
            }}
          />
        </div>
      )}
    </>
  )
}
