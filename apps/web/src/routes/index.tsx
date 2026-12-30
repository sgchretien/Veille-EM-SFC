import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { createFileRoute, redirect } from "@tanstack/react-router";

import { listBriefings, runBriefing } from "@/api/generated/sdk.gen";
import { unwrap } from "@/api/unwrap";

type SourceItem = {
  title: string;
  url: string;
  source: string;
  published_at?: string | null;
  summary: string;
  category: "medical" | "social" | "legal";
};

type BriefingContent = {
  title: string;
  summary: string;
  items: SourceItem[];
  questions_for_professionals: string[];
  warnings: string[];
};

type Briefing = {
  id: string;
  created_at: string;
  title: string;
  content: BriefingContent;
};

const Home = () => {
  const queryClient = useQueryClient();
  const { data: briefings = [], isLoading, error } = useQuery({
    queryKey: ["briefings"],
    queryFn: async () =>
      (await unwrap(listBriefings({ throwOnError: true }))) as Briefing[],
  });
  const run = useMutation({
    mutationFn: async () => unwrap(runBriefing({ throwOnError: true })),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ["briefings"] }),
  });

  return (
    <main className="mx-auto flex min-h-full max-w-4xl flex-col gap-6 p-8">
      <header className="flex flex-col gap-3">
        <p className="text-sm text-gray-500">Veille médicale, sociale et juridique</p>
        <h1 className="text-3xl font-semibold">Veille EM/SFC</h1>
        <p className="text-gray-600">
          Briefings hebdomadaires sourcés sur la recherche ME/SFC et les évolutions françaises.
          Ces synthèses ne remplacent pas l’avis d’un professionnel.
        </p>
        <button
          type="button"
          className="w-fit rounded bg-black px-4 py-2 text-white disabled:opacity-50"
          disabled={run.isPending}
          onClick={() => run.mutate()}
        >
          {run.isPending ? "Lancement…" : "Lancer une veille"}
        </button>
        {run.isError ? <p className="text-sm text-red-600">{run.error.message}</p> : null}
      </header>

      {isLoading ? <p>Chargement des briefings…</p> : null}
      {error ? <p className="text-sm text-red-600">{error.message}</p> : null}
      {!isLoading && briefings.length === 0 ? <p>Aucun briefing pour le moment.</p> : null}

      <section className="flex flex-col gap-4">
        {briefings.map((briefing) => (
          <article key={briefing.id} className="rounded border p-5">
            <p className="text-sm text-gray-500">
              {new Date(briefing.created_at).toLocaleDateString("fr-FR")}
            </p>
            <h2 className="mt-1 text-xl font-semibold">{briefing.title}</h2>
            <p className="mt-2 whitespace-pre-wrap">{briefing.content.summary}</p>

            {briefing.content.items.length > 0 ? (
              <ul className="mt-4 flex flex-col gap-2">
                {briefing.content.items.map((item) => (
                  <li key={item.url}>
                    <a className="underline" href={item.url} target="_blank" rel="noreferrer">
                      {item.title}
                    </a>
                    <span className="text-sm text-gray-500"> — {item.source}</span>
                    <p className="text-sm">{item.summary}</p>
                  </li>
                ))}
              </ul>
            ) : null}

            {briefing.content.questions_for_professionals.length > 0 ? (
              <div className="mt-4">
                <h3 className="font-medium">Questions à valider avec un professionnel</h3>
                <ul className="list-disc pl-5">
                  {briefing.content.questions_for_professionals.map((question) => (
                    <li key={question}>{question}</li>
                  ))}
                </ul>
              </div>
            ) : null}

            {briefing.content.warnings.length > 0 ? (
              <ul className="mt-4 list-disc pl-5 text-sm text-amber-700">
                {briefing.content.warnings.map((warning) => (
                  <li key={warning}>{warning}</li>
                ))}
              </ul>
            ) : null}
          </article>
        ))}
      </section>
    </main>
  );
};

export const Route = createFileRoute("/")({
  beforeLoad: ({ context }) => {
    const to = context.landingPath();

    if (to !== undefined && to !== "" && to !== "/") {
      throw redirect({ href: to });
    }
  },
  component: Home,
});
