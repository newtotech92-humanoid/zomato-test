import { Outlet } from 'react-router-dom'
import { useRecommendation } from '../context/RecommendationContext'
import { Footer } from './Footer'
import { Header } from './Header'

export function Layout() {
  const { prefs } = useRecommendation()
  const locationLabel = prefs?.location
    ? `Bengaluru / ${prefs.location}`
    : 'Bengaluru'

  return (
    <>
      <Header locationLabel={locationLabel} />
      <main>
        <Outlet />
      </main>
      <Footer />
    </>
  )
}
