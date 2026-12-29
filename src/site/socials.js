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
