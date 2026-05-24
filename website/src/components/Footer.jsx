export default function Footer() {
  return (
    <footer className="bg-gray-900 text-gray-400 py-12 px-6">
      <div className="max-w-6xl mx-auto flex flex-col md:flex-row items-center justify-between gap-4">
        <div className="flex items-center gap-2 text-white font-bold text-lg">
          <span className="text-xl">🏠</span> George IA
        </div>
        <p className="text-sm text-center">
          Agent immobilier virtuel — gestion locative intelligente
        </p>
        <p className="text-sm">© {new Date().getFullYear()} George IA. Tous droits réservés.</p>
      </div>
    </footer>
  )
}
