import { useEffect, useState } from 'react'
import { alertsApi } from '../alertsApi'

/** Botón para seguir un instrumento: recibirás alertas sobre él. */
export function FollowButton({ id }: { id: number }) {
  const [following, setFollowing] = useState<boolean | null>(null)

  useEffect(() => {
    alertsApi.watchlist().then((ids) => setFollowing(ids.includes(id))).catch(() => setFollowing(null))
  }, [id])

  if (following === null) return null
  return (
    <button
      className={`pill ${following ? 'active' : ''}`}
      title={following ? 'Recibes alertas de caídas, analistas, riesgos y noticias' : 'Recibir alertas sobre este valor'}
      onClick={async () => {
        await (following ? alertsApi.unfollow(id) : alertsApi.follow(id))
        setFollowing(!following)
      }}
    >
      {following ? '★ Siguiendo' : '☆ Seguir'}
    </button>
  )
}
