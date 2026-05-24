import { useState } from 'react'

export default function Navbar() {
  const [open, setOpen] = useState(false)

  const links = [
    { label: 'Fonctionnalités', href: '#features' },
    { label: 'Comment ça marche', href: '#how' },
    { label: 'Contact', href: '#contact' },
  ]

  return (
    <nav className="fixed top-0 inset-x-0 z-50 bg-white/90 backdrop-blur border-b border-gray-100">
      <div className="max-w-6xl mx-auto px-6 flex items-center justify-between h-16">
        <a href="#" className="flex items-center gap-2 font-bold text-xl text-indigo-700">
          <span className="text-2xl">🏠</span> George IA
        </a>

        <ul className="hidden md:flex gap-8 text-sm text-gray-600">
          {links.map(l => (
            <li key={l.href}>
              <a href={l.href} className="hover:text-indigo-600 transition-colors">{l.label}</a>
            </li>
          ))}
        </ul>

        <a
          href="#contact"
          className="hidden md:inline-flex items-center gap-2 bg-indigo-600 text-white text-sm px-4 py-2 rounded-full hover:bg-indigo-700 transition-colors"
        >
          Demander une démo
        </a>

        <button
          className="md:hidden text-gray-600"
          onClick={() => setOpen(!open)}
          aria-label="Menu"
        >
          <svg className="w-6 h-6" fill="none" stroke="currentColor" viewBox="0 0 24 24">
            {open
              ? <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M6 18L18 6M6 6l12 12" />
              : <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={2} d="M4 6h16M4 12h16M4 18h16" />
            }
          </svg>
        </button>
      </div>

      {open && (
        <div className="md:hidden bg-white border-t border-gray-100 px-6 py-4 flex flex-col gap-4 text-sm text-gray-600">
          {links.map(l => (
            <a key={l.href} href={l.href} onClick={() => setOpen(false)} className="hover:text-indigo-600">{l.label}</a>
          ))}
          <a href="#contact" className="bg-indigo-600 text-white text-center px-4 py-2 rounded-full hover:bg-indigo-700 transition-colors">
            Demander une démo
          </a>
        </div>
      )}
    </nav>
  )
}
