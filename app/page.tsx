"use client";

import Link from "next/link";

const features = [
  {
    title: "Базовый режим",
    description:
      "Молниеносный поиск треков по названию или исполнителю. Нажмите кнопку и получите MP3 прямо в Telegram."
  },
  {
    title: "Расширенный режим",
    description:
      "Умные рекомендации, персональные плейлисты и динамичные миксы, основанные на Last.fm и вашей истории."
  },
  {
    title: "Offline-first",
    description:
      "Скачивайте и слушайте музыку где угодно. MelodyForge хранит ваши загрузки и помогает находить новые треки."
  }
];

const steps = [
  "Добавьте бота @MelodyForgeBot в Telegram (используйте свой токен при запуске).",
  "Выберите режим — базовый или расширенный.",
  "Отправьте запрос: название песни, исполнителя или жанр.",
  "Наслаждайтесь прямыми загрузками и персональными рекомендациями."
];

export default function Page() {
  return (
    <main className="container">
      <h1 className="title">MelodyForge</h1>
      <p className="subtitle">
        Telegram-бот на Python, который объединяет умный поиск, Last.fm рекомендации и загрузку треков через yt-dlp.
        Всё готово к деплою: просто вставьте токены и запускайте.
      </p>

      <div className="grid">
        {features.map((feature) => (
          <div className="card" key={feature.title}>
            <h3>{feature.title}</h3>
            <p>{feature.description}</p>
          </div>
        ))}
      </div>

      <div className="card" style={{ marginTop: "2rem" }}>
        <h3>Как начать</h3>
        <ol className="list">
          {steps.map((step) => (
            <li key={step} style={{ marginBottom: "0.75rem" }}>
              {step}
            </li>
          ))}
        </ol>
      </div>

      <Link className="cta" href="https://t.me" target="_blank" rel="noopener noreferrer">
        Открыть Telegram
      </Link>

      <p className="footer">Под капотом: python-telegram-bot v20, yt-dlp, Last.fm API, SQLite и Next.js.</p>
    </main>
  );
}
