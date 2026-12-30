export const socials = [
  {
    "id": "facebook",
    "label": "Facebook",
    "href": "https://www.facebook.com/Studio-Cassette-111576523718276/"
  },
  {
    "id": "vk",
    "label": "VK",
    "href": "https://vk.com/studio.cassette"
  },
  {
    "id": "instagram",
    "label": "Instagram",
    "href": "https://www.instagram.com/studio.cassette/"
  },
  {
    "id": "telegram",
    "label": "Telegram",
    "href": "https://t.me/+375291777085"
  },
  {
    "id": "viber",
    "label": "Viber",
    "href": "viber://chat?number=+375291777085"
  }
];

export const homeSocials = socials.filter(item => item.id !== 'viber');

// The choir has its own profile, separate from the studio-wide social links.
export const choirSocial = Object.freeze({
  href: 'https://www.tiktok.com/@cassette.choir',
  ru: { heading: 'Посмотрите, как поёт наш хор', text: 'Выступления и репетиции хора Cassette в TikTok.', label: 'Смотреть хор Cassette в TikTok' },
  be: { heading: 'Паглядзіце, як спявае наш хор', text: 'Выступленні і рэпетыцыі хору Cassette у TikTok.', label: 'Глядзець хор Cassette у TikTok' },
});

export function choirSocialFor(info) {
  return info.id === 'choir' || (info.kind === 'article' && info.service === 'choir')
    ? { href: choirSocial.href, ...choirSocial[info.locale] }
    : null;
}
