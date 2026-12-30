// USD reference amounts, derived from the published BYN tariffs at the migration rate.
export const fallbackRate = 3.0152;
const usd = (amount) => amount / fallbackRate;
const plans = (entries) => entries.map(([id, count, amount, minutes]) => ({ id, count, usd: usd(amount), minutes }));
const individual = plans([['trial',1,35,45],['single',1,60,45],['4',4,215,45],['8',8,395,45],['12',12,580,45],['16',16,795,45],['single60',1,80,60],['4-60',4,285,60],['8-60',8,525,60],['12-60',12,770,60]]);
export const directions = [
  ['vocal','Вокал','Вакал',individual], ['guitar','Гитара','Гітара',individual],
  ['piano','Фортепиано','Фартэпіяна',individual], ['ukulele','Укулеле','Укулеле',individual],
  ['violin','Скрипка','Скрыпка',individual],
  ['ensemble','Вокальный ансамбль','Вакальны ансамбль',plans([['single',1,40],['4',4,145],['8',8,270]])],
  ['choir','Хор','Хор',plans([['single',1,30],['4',4,98]])],
  ['band','UKU BAND','UKU BAND',plans([['single',1,35],['4',4,115]])],
].map(([id,ru,be,tariffs]) => ({id,ru,be,tariffs}));
export const toByn = (amount, rate = fallbackRate) => Math.round(amount * rate);
export const tariffByn = (tariff, rate = fallbackRate) => tariff.byn === undefined ? toByn(tariff.usd, rate) : Math.round(tariff.byn);
export const validRate = (rate) => typeof rate === 'number' && Number.isFinite(rate) && rate > 0;
