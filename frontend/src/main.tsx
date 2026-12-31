import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { ClerkProvider, Show, SignInButton, UserButton, useAuth, useUser } from '@clerk/react'
import App from './App'
import './index.css'

const publishableKey = (import.meta.env.VITE_CLERK_PUBLISHABLE_KEY || '').trim()
const clerkEnabled =
  publishableKey.startsWith('pk_test_') || publishableKey.startsWith('pk_live_')
    ? !publishableKey.includes('replace_me') && publishableKey.length > 24
    : false

function ClerkAppShell() {
  const { getToken } = useAuth()
  const { user } = useUser()
  const userLabel =
    user?.primaryEmailAddress?.emailAddress || user?.fullName || user?.username || 'Signed in'

  const safeGetToken = async () => {
    try {
      return await getToken()
    } catch {
      return null
    }
  }

  return (
    <>
      <Show when="signed-in">
        <App
          auth={{
            getToken: safeGetToken,
            userLabel,
            clerkEnabled: true,
            authControls: <UserButton />,
          }}
        />
      </Show>
      <Show when="signed-out">
        <div className="flex min-h-screen flex-col items-center justify-center bg-slate-950 px-6 text-center text-slate-100">
          <div className="card max-w-md p-8">
            <h1 className="text-xl font-semibold text-white">Blog Writing Agent</h1>
            <p className="mt-2 text-sm text-slate-400">
              Sign in to generate and manage LangGraph-powered technical blog posts.
            </p>
            <div className="mt-6">
              <SignInButton mode="modal">
                <button type="button" className="btn-primary w-full">
                  Sign in
                </button>
              </SignInButton>
            </div>
          </div>
        </div>
      </Show>
    </>
  )
}

function DevAppShell() {
  return (
    <App
      auth={{
        getToken: async () => null,
        userLabel: 'dev-user (local)',
        clerkEnabled: false,
        authControls: (
          <span className="rounded-full border border-amber-500/40 bg-amber-500/10 px-2.5 py-0.5 text-[11px] font-medium text-amber-300">
            DEV AUTH
          </span>
        ),
      }}
    />
  )
}

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {clerkEnabled ? (
      <ClerkProvider publishableKey={publishableKey}>
        <ClerkAppShell />
      </ClerkProvider>
    ) : (
      <DevAppShell />
    )}
  </StrictMode>,
)
