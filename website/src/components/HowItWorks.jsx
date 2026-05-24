const steps = [
  {
    number: '01',
    title: 'Ajoutez vos propriétaires et locataires',
    description:
      'En quelques secondes, George crée les profils, envoie les messages de bienvenue et configure les rappels automatiques.',
  },
  {
    number: '02',
    title: 'George surveille vos paiements',
    description:
      'Connecté à votre banque, George détecte chaque virement, met à jour le statut du loyer et envoie la quittance.',
  },
  {
    number: '03',
    title: 'Il communique à votre place',
    description:
      'Relances automatiques, réponses aux locataires sur WhatsApp, envoi de documents — tout est géré sans intervention.',
  },
  {
    number: '04',
    title: 'Vous gardez le contrôle',
    description:
      'Tableau de bord en temps réel, alertes importantes, et possibilité d\'intervenir à tout moment si vous le souhaitez.',
  },
]

export default function HowItWorks() {
  return (
    <section id="how" className="py-24 bg-indigo-50 px-6">
      <div className="max-w-5xl mx-auto">
        <div className="text-center mb-16">
          <h2 className="text-4xl font-bold text-gray-900 mb-4">Comment ça marche ?</h2>
          <p className="text-lg text-gray-500 max-w-xl mx-auto">
            George s'intègre à votre workflow existant en quelques minutes.
          </p>
        </div>

        <div className="space-y-6">
          {steps.map((step, i) => (
            <div
              key={step.number}
              className="flex gap-6 bg-white rounded-2xl p-6 shadow-sm hover:shadow-md transition-shadow"
            >
              <div className="flex-shrink-0 w-14 h-14 bg-indigo-600 text-white rounded-xl flex items-center justify-center font-bold text-lg">
                {step.number}
              </div>
              <div>
                <h3 className="text-lg font-semibold text-gray-900 mb-1">{step.title}</h3>
                <p className="text-gray-500 text-sm leading-relaxed">{step.description}</p>
              </div>
            </div>
          ))}
        </div>
      </div>
    </section>
  )
}
