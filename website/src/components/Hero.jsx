export default function Hero() {
  return (
    <section className="pt-32 pb-20 bg-gradient-to-br from-indigo-50 via-white to-purple-50 text-center px-6">
      <div className="max-w-4xl mx-auto">
        <span className="inline-block bg-indigo-100 text-indigo-700 text-sm font-medium px-4 py-1.5 rounded-full mb-6">
          Agent immobilier propulsé par l'IA
        </span>

        <h1 className="text-5xl md:text-6xl font-bold text-gray-900 leading-tight mb-6">
          Rencontrez <span className="text-indigo-600">George IA</span>,<br />
          votre gestionnaire locatif intelligent
        </h1>

        <p className="text-xl text-gray-500 max-w-2xl mx-auto mb-10">
          George gère vos locations 24h/24 — relances de loyer, quittances automatiques,
          communication WhatsApp avec vos locataires, et bien plus encore.
        </p>

        <div className="flex flex-col sm:flex-row gap-4 justify-center">
          <a
            href="#contact"
            className="bg-indigo-600 text-white px-8 py-3.5 rounded-full text-base font-medium hover:bg-indigo-700 transition-colors shadow-lg shadow-indigo-200"
          >
            Essayer George gratuitement
          </a>
          <a
            href="#how"
            className="bg-white text-gray-700 px-8 py-3.5 rounded-full text-base font-medium border border-gray-200 hover:border-indigo-300 hover:text-indigo-600 transition-colors"
          >
            Voir comment ça marche
          </a>
        </div>

        <div className="mt-16 flex flex-wrap justify-center gap-8 text-sm text-gray-500">
          {[
            { value: '24/7', label: 'Disponible' },
            { value: '100%', label: 'Automatisé' },
            { value: '< 1min', label: 'Temps de réponse' },
          ].map(stat => (
            <div key={stat.label} className="flex flex-col items-center">
              <span className="text-3xl font-bold text-indigo-600">{stat.value}</span>
              <span>{stat.label}</span>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
