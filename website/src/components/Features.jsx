const features = [
  {
    icon: '💬',
    title: 'Communication WhatsApp',
    description:
      'George répond instantanément à vos locataires sur WhatsApp — questions sur le loyer, demandes de documents, rappels de paiement.',
  },
  {
    icon: '🧾',
    title: 'Quittances automatiques',
    description:
      'Dès qu\'un paiement est détecté, George génère et envoie automatiquement la quittance de loyer au locataire.',
  },
  {
    icon: '🏦',
    title: 'Détection des paiements',
    description:
      'Connexion à votre banque via Open Banking : George identifie les virements entrants et les rapproche de vos contrats.',
  },
  {
    icon: '📧',
    title: 'Notifications email',
    description:
      'Votre équipe et vos locataires reçoivent des emails automatiques à chaque étape importante : onboarding, retard, renouvellement.',
  },
  {
    icon: '📋',
    title: 'Gestion des contrats',
    description:
      'Création et signature électronique des contrats de location, archivage automatique et rappels d\'échéance.',
  },
  {
    icon: '👤',
    title: 'Multi-propriétaires',
    description:
      'Un seul George gère plusieurs propriétaires et leurs parcs immobiliers avec des espaces cloisonnés et sécurisés.',
  },
]

export default function Features() {
  return (
    <section id="features" className="py-24 bg-white px-6">
      <div className="max-w-6xl mx-auto">
        <div className="text-center mb-16">
          <h2 className="text-4xl font-bold text-gray-900 mb-4">Tout ce que fait George pour vous</h2>
          <p className="text-lg text-gray-500 max-w-xl mx-auto">
            Un agent IA qui remplace des heures de gestion administrative chaque mois.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-8">
          {features.map(f => (
            <div
              key={f.title}
              className="bg-gray-50 rounded-2xl p-6 hover:shadow-md hover:-translate-y-1 transition-all duration-200"
            >
              <div className="text-4xl mb-4">{f.icon}</div>
              <h3 className="text-lg font-semibold text-gray-900 mb-2">{f.title}</h3>
              <p className="text-gray-500 text-sm leading-relaxed">{f.description}</p>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
