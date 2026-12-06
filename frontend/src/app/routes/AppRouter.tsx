import { lazy, Suspense } from 'react'
import { BrowserRouter, Link, Route, Routes } from 'react-router-dom'
const Home = lazy(() => import('@/pages/home').then((module) => ({ default: module.Home })))
const Join = lazy(() => import('@/pages/join').then((module) => ({ default: module.Join })))
const Account = lazy(() =>
  import('@/pages/account').then((module) => ({ default: module.Account })),
)
const Room = lazy(() => import('@/pages/room').then((module) => ({ default: module.Room })))
import { Brand } from '@/shared/ui/Brand'
import { Toaster } from '@/shared/ui/Toaster'
export default function App() {
  return (
    <BrowserRouter>
      <a href="#main-content" className="skip-link">
        К основному содержимому
      </a>
      <Toaster />
      <div id="main-content" tabIndex={-1}>
        <Suspense
          fallback={
            <p className="entry-main" role="status">
              Загружаем Unison…
            </p>
          }
        >
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/join/:roomId" element={<Join />} />
            <Route path="/room/:roomId" element={<Room />} />
            <Route path="/account" element={<Account />} />
            <Route
              path="*"
              element={
                <div className="entry-page">
                  <header className="site-header">
                    <Brand />
                  </header>
                  <main className="entry-main">
                    <h1>Здесь пока тихо.</h1>
                    <p className="entry-description">
                      Такой страницы нет. Проверьте адрес или вернитесь на главную и создайте
                      комнату.
                    </p>
                    <Link to="/" className="button button-primary">
                      На главную
                    </Link>
                  </main>
                </div>
              }
            />
          </Routes>
        </Suspense>
      </div>
    </BrowserRouter>
  )
}
