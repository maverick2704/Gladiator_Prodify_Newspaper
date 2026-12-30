import { useState } from 'react'

export default function LoginPage({ onLogin, error, loading }) {
  const [username, setUsername] = useState('')
  const [password, setPassword] = useState('')
  const [show, setShow] = useState(false)

  async function submit(event) {
    event.preventDefault()
    await onLogin(username.trim(), password)
  }

  return <main className="flex min-h-screen items-center justify-center bg-[#f5f5fb] p-5 text-[#1d1b4c]">
    <div className="grid w-full max-w-[1340px] overflow-hidden rounded-xl border border-[#d9ddef] bg-white shadow-sm lg:min-h-[690px] lg:grid-cols-2">
      <section className="bg-[#1d1b4c] p-8 text-white sm:p-12 lg:p-14">
        <div className="flex items-center gap-4"><span className="flex h-11 w-11 items-center justify-center rounded-xl bg-[#4e44eb] text-3xl font-bold">P</span><span className="text-3xl font-bold">prodify</span></div>
        <h1 className="mt-14 max-w-[490px] text-4xl font-bold leading-tight sm:text-5xl lg:mt-20">Work insights,<br />at a glance.</h1>
        <p className="mt-6 max-w-[540px] text-lg leading-relaxed text-[#d3d2ec] sm:text-2xl">Your weekly activity, sprint results and latest backlog in one secure newspaper.</p>
        <div className="mt-12 grid gap-7 text-sm sm:mt-20 sm:text-base">
          {[["Weekly activity", "Current and past"], ["Sprint insights", "Selected sprint"], ["Additional insights", "Latest snapshot"]].map(([label, note]) => <div key={label} className="flex items-center gap-4"><span className="h-4 w-4 shrink-0 rounded-full bg-[#8c98ff]" /><strong>{label}</strong><span className="ml-auto text-[#c7c6de]">{note}</span></div>)}
        </div>
      </section>
      <section className="flex items-center p-8 sm:p-12 lg:px-20">
        <form className="w-full" onSubmit={submit}>
          <h2 className="text-3xl font-bold sm:text-4xl">Sign in to Prodify</h2>
          <p className="mt-3 text-[#66718d]">Use your assigned demo account.</p>
          <label className="mt-10 block text-sm font-semibold" htmlFor="username">User ID</label>
          <input id="username" autoComplete="username" autoFocus required value={username} onChange={event => setUsername(event.target.value)} placeholder="Enter user ID" className="form-input mt-2" />
          <label className="mt-6 block text-sm font-semibold" htmlFor="password">Password</label>
          <div className="relative mt-2"><input id="password" autoComplete="current-password" required type={show ? 'text' : 'password'} value={password} onChange={event => setPassword(event.target.value)} placeholder="Enter password" className="form-input pr-16" /><button type="button" onClick={() => setShow(!show)} className="absolute inset-y-0 right-3 text-sm font-semibold text-[#5145ec]">{show ? 'Hide' : 'Show'}</button></div>
          {error && <p role="alert" className="mt-4 text-sm text-red-700">{error}</p>}
          <button disabled={loading} className="mt-10 w-full rounded-lg bg-[#4e44eb] px-4 py-4 text-sm font-semibold text-white hover:bg-[#4138c8] disabled:opacity-60">{loading ? 'Signing in…' : 'Sign in'}</button>
          <p className="mt-7 rounded-lg bg-[#edeeff] p-4 text-sm leading-relaxed">Your role and team are assigned by your account. You cannot change them here.</p>
        </form>
      </section>
    </div>
  </main>
}
