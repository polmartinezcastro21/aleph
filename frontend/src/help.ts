/** Explicaciones de cada apartado de Aleph: qué es, cómo se lee y qué significa tu número.
 *  Los botones «?» (components/Help.tsx) y los bloques «Cómo leer esta sección» salen de aquí. */

export type HelpEntry = {
  title: string
  what: string
  how?: string
  points?: string[]
  /** Interpreta un número concreto (en tanto por uno si es un porcentaje). */
  read?: (v: number) => string
}

const p = (v: number, d = 1) => `${(v * 100).toLocaleString('es-ES', { maximumFractionDigits: d })} %`
const n = (v: number, d = 1) => v.toLocaleString('es-ES', { maximumFractionDigits: d })

const HELP_DATA = {
  // ---------- Páginas ----------
  home: {
    title: 'Inicio',
    what: 'Un resumen de todo en una pantalla: cómo van tus objetivos, lo que llevas gastado este mes, los avisos pendientes, tu Excel y lo que llevas de impuestos este año.',
    how: 'Cada tarjeta lleva a su sección. Si una está vacía es que aún no hay datos (por ejemplo, sin carteras ni gastos).',
  },
  portfolios: {
    title: 'Carteras',
    what: 'Tus inversiones: cuánto has metido, cuánto valen hoy, cuánto has ganado y cómo de arriesgadas son. Las carteras «reales» son tu dinero; las «de práctica» sirven para probar ideas sin que cuenten para Hacienda.',
    how: 'Arriba tienes las cifras clave de la cartera elegida; debajo, su evolución, las operaciones y las posiciones (lo que tienes ahora).',
    points: [
      'Ganancia: lo que valen hoy tus inversiones menos lo que te costaron.',
      'Rentabilidad (TWR): cómo lo han hecho las inversiones, sin contar cuándo metiste el dinero. Es la que se compara con fondos e índices.',
      'TIR (XIRR): lo que ha rendido tu dinero al año, teniendo en cuenta cuándo metiste cada euro.',
      'Riesgo: cuánto sube y baja la cartera en un año normal.',
    ],
  },
  planning: {
    title: 'Objetivos y plan',
    what: 'Para decidir hacia dónde vas: metas de ahorro, el reparto que quieres tener (por ejemplo 80 % bolsa y 20 % bonos), cómo repartir lo que aportes cada mes y una simulación de cuánto podrías tener en el futuro.',
    how: 'Define primero tus objetivos y tu reparto ideal; después usa «¿Cómo reparto mi aportación?» cada vez que vayas a meter dinero.',
  },
  expenses: {
    title: 'Gastos',
    what: 'En qué se va tu dinero: los movimientos de tu cuenta del banco, clasificados por categorías (supermercado, casa, ocio…), con presupuestos y tu capacidad de ahorro.',
    how: 'Los movimientos entran importando el extracto, con la carpeta vigilada o conectando el banco. Si una categoría está mal, cámbiala: Aleph aprende y la próxima vez acierta.',
  },
  tax: {
    title: 'Impuestos',
    what: 'Lo que tus inversiones suman a la declaración de la renta (IRPF): las ganancias o pérdidas al vender y los dividendos, con las reglas españolas.',
    how: 'Elige el año (o un mes) arriba. «Cuota estimada» es lo que pagarías por esta parte; las retenciones ya pagadas se restan. Es una estimación para preparar la declaración, no asesoramiento fiscal.',
    points: [
      'FIFO: al vender, se venden primero las participaciones más antiguas.',
      'Los traspasos entre fondos no pagan impuestos hasta que vendes de verdad.',
      'Regla de los dos meses: si vendes con pérdidas y recompras lo mismo poco antes o después, la pérdida se aplaza.',
      'Las pérdidas restan de las ganancias, y las que sobran se pueden usar en los 4 años siguientes.',
    ],
  },
  analysis: {
    title: 'Empresas',
    what: 'Un buscador de empresas de la bolsa española, europea y estadounidense, con sus cuentas, ratios y puntuaciones calculadas por Aleph.',
    how: 'Ordena por cualquier columna y entra en una empresa para ver su ficha. Las puntuaciones van de 0 a 100 respecto a las demás empresas: ayudan a comparar, no dicen qué comprar.',
    points: [
      'Valor justo: cuánto podría valer la acción según varios modelos. «+20 %» = el modelo cree que vale un 20 % más que su precio.',
      'Salud: nota de 1 a 5 sobre la solidez financiera (deuda, caja, beneficios).',
      'En el Laboratorio se comprueba si estas cifras habrían acertado en el pasado.',
    ],
  },
  funds: {
    title: 'Fondos',
    what: 'Fondos indexados y ETFs para comparar: lo que cuestan, lo que han rendido, cuánto se mueven y lo que se han dejado frente al índice que copian.',
    how: 'Fíjate sobre todo en la comisión (TER) y en el «coste real» frente a su referencia: entre dos fondos que copian el mismo índice, suele ganar el más barato.',
  },
  market: {
    title: 'Precios',
    what: 'Todos los valores que sigue Aleph y sus cotizaciones, actualizadas cada tarde, con el control de calidad de cada descarga.',
  },
  news: {
    title: 'Noticias',
    what: 'Noticias de las empresas de la bolsa española, leídas por una IA en tu ordenador que dice de qué tratan, si son buenas o malas y si importan.',
    how: 'Una noticia negativa no significa vender: sirve para enterarte de lo que pasa con lo que tienes o sigues.',
  },
  lab: {
    title: 'Laboratorio',
    what: 'Experimentos con datos reales del pasado para comprobar ideas de inversión: qué ha funcionado, con qué frecuencia y si podría haber sido casualidad.',
    how: 'El pasado no garantiza el futuro. Fíjate en cuántos casos hay detrás de cada resultado: con pocos casos, cualquier conclusión es débil.',
  },
  alerts: {
    title: 'Alertas',
    what: 'Avisos sobre lo que tienes o sigues: caídas fuertes, cambios de los analistas, señales de riesgo, noticias negativas y fallos al actualizar datos. Y los informes mensuales en PDF.',
    how: 'Una alerta es para que mires algo, no una orden de compra o venta.',
  },

  rankings: {
    title: 'Rankings',
    what: 'Ordena acciones, ETFs y fondos según lo que busques: crecer, equilibrio, seguridad o dividendos. También puedes elegir tú cuánto pesa cada cosa.',
    how: 'Cada inversión recibe una nota de 0 a 100: es su posición media frente a las demás en los criterios elegidos (100 = la primera en todo). Ordena el pasado según tus prioridades; no predice el futuro.',
    points: [
      'Máximo crecimiento: lo que más ha subido. Más ganancia posible, más sustos.',
      'Equilibrado: lo que mejor paga el riesgo que corre (Sharpe).',
      'Lo más seguro: lo que menos se mueve y menos ha caído.',
      'Rentas: empresas sólidas con buen dividendo.',
    ],
  },
  comparator: {
    title: 'Comparador',
    what: 'Pon de 2 a 4 inversiones (acciones, ETFs o fondos) una al lado de otra: sus cifras, cuál gana en cada una, para qué tipo de inversor es mejor cada una y cuánto habrían hecho 100 €. Búscalas en el Comparador o márcalas con la casilla «Comparar» en Rankings y en Fondos.',
    how: 'La flecha ↑ indica que en esa cifra más es mejor; la ↓, que menos es mejor. En verde, la mejor de cada fila.',
  },

  calendar: {
    title: 'Calendario',
    what: 'Las próximas presentaciones de resultados y fechas sin derecho a dividendo de las empresas que sigue Aleph, marcando las que tienes o sigues, y cuánto cobrarás en dividendos con lo que tienes hoy.',
    how: 'Los días de resultados la cotización se mueve más de lo normal. Para cobrar un dividendo hay que tener la acción antes de su «fecha sin derecho».',
  },
  wealth: {
    title: 'Patrimonio total',
    what: 'Todo lo que tienes menos lo que debes: tus inversiones (se suman solas desde tus carteras reales), tus cuentas y efectivo, tu casa, tu coche o tu plan de pensiones, y tus deudas (hipoteca, préstamos, tarjetas).',
    how: 'Apunta cada cosa con su valor de hoy y actualízala cuando cambie (con una vez al mes basta). Aleph guarda una foto cada día para que veas cómo evoluciona, y te dice cuántos meses de gastos cubre tu liquidez y cuánto pesan tus deudas.',
    points: ['La liquidez es lo que puedes usar ya (cuentas y efectivo). Lo habitual es tener un colchón de 3 a 6 meses de gastos; lo que sobre, mejor invertido.'],
  },
  mobile_notify: {
    title: 'Avisos en el móvil',
    what: 'Las alertas de Aleph (caídas fuertes, señales de peligro, compras de directivos, empresas que entran en tus filtros…) te llegan al móvil como una notificación, aunque no tengas Aleph abierto.',
    how: 'Ajustes (la rueda de arriba a la derecha) → Avisos en el móvil → Activar. Instala la app gratuita ntfy, escanea el código QR y pulsa «Enviar una prueba». Puedes elegir recibir todas, solo los avisos o solo las graves.',
    points: ['Funciona mientras el PC esté encendido (las alertas se revisan cada hora con Aleph abierto y cada tarde con la actualización diaria). Los avisos pasan por el servidor gratuito de ntfy con un canal secreto; no se envían importes.'],
  },
  screens: {
    title: 'Filtros avanzados y guardados',
    what: 'Combina reglas para encontrar empresas (por ejemplo: salud al menos 4, PER como mucho 15, Prueba de la tesis no es «Señales de peligro»). Solo salen las que cumplen todas. Puedes guardar el filtro con un nombre y Aleph te avisa en Alertas cuando una empresa nueva empieza a cumplirlo.',
    how: 'Pulsa «+ Añadir regla», elige el dato, la condición y el valor. Los porcentajes se escriben como tal (15 = 15 %). Tus filtros guardados salen en el desplegable «Mis filtros guardados»; los que avisan llevan 🔔.',
    points: ['El aviso se revisa con las alertas (cada tarde y cada hora con Aleph abierta). La primera vez solo apunta las que ya cumplen: avisa de las que entran después.'],
  },
  heatmap: {
    title: 'Mapa del mercado',
    what: 'Todas las empresas de un mercado de un vistazo: cada rectángulo es una empresa, más grande cuanto más vale en bolsa, agrupadas por sector. Verde si ha subido en el periodo elegido; rojo si ha bajado; más intenso cuanto más se ha movido.',
    how: 'Sirve para ver en segundos qué está pasando: si sube todo, si es cosa de un sector o de unas pocas empresas grandes. «En conjunto» es la media ponderada por tamaño (lo que haría un índice).',
    points: ['Idea de Finviz. Pulsa cualquier empresa para abrir su ficha.'],
  },
  technical: {
    title: 'Indicadores técnicos',
    what: 'Herramientas que miran solo el precio. La media de 200 sesiones (unos 10 meses) marca la tendencia de fondo: por encima, alcista; por debajo, bajista. La de 50 sesiones (unos 2 meses y medio), la de medio plazo. El RSI (0 a 100) mide si ha subido o bajado muy deprisa.',
    how: 'Cuando la media de 50 cruza hacia arriba la de 200 se llama «cruce dorado» (señal alcista); hacia abajo, «cruce de la muerte». RSI por encima de 70 = «sobrecompra»; por debajo de 30 = «sobreventa».',
    points: [
      'Sirven para ver el momento y el ánimo del mercado, no lo que vale la empresa. Las señales fallan a menudo: úsalas como complemento.',
      'Se activan con las casillas debajo del gráfico; Aleph recuerda cuáles tienes puestas.',
    ],
  },
  strategies: {
    title: 'Estrategias en directo',
    what: 'Carteras ficticias que cada mes «compran» las 10 primeras empresas de una regla (las de «Números sólidos», las más baratas, las de más calidad con foso…) y se siguen con precios reales desde el día en que empezaron. Es la prueba en tiempo real de las puntuaciones de Aleph: aquí no se puede hacer trampa, porque nadie conoce el futuro.',
    how: 'Compara cada estrategia con «Todas», la media de todas las empresas grandes. Una regla solo merece confianza si la bate de forma constante durante años; los primeros meses son puro ruido.',
    points: [
      'Idea de los ProPicks de InvestingPro, pero enseñando también las que no funcionan.',
      'Solo empresas de más de 1.000 millones (las pequeñas apenas se negocian). Sin comisiones, impuestos ni efecto divisa.',
    ],
  },
  fund_picks: {
    title: 'La opción más barata de cada categoría',
    what: 'Para cada tipo de inversión (mundo, S&P 500, emergentes, bonos…), el fondo indexado y el ETF que menos te cuestan de verdad. Dos fondos que copian el mismo índice dan casi lo mismo: lo que los diferencia es el coste.',
    how: '«Cuesta» es lo que el fondo se queda por detrás de un ETF de referencia de su índice en los últimos 3 años, más la comisión de esa referencia: incluye la comisión (TER) y los costes ocultos. Más bajo es mejor. Si el fondo tiene menos de 2 años o se mueve distinto de la referencia, se usa su comisión.',
    points: [
      'Fondo indexado: en España se puede traspasar a otro fondo sin pagar impuestos, y se puede aportar cualquier cantidad. ETF: se compra en bolsa como una acción; al venderlo pagas impuestos por lo ganado, aunque a veces es algo más barato.',
      'No es una recomendación: elige primero la categoría que encaja contigo y después, dentro de ella, la opción más barata.',
    ],
  },
  builder: {
    title: 'Constructor de cartera',
    what: 'Te propone una cartera de fondos indexados según cuánto riesgo quieras asumir: qué parte en acciones del mundo, en emergentes y en bonos, y para cada parte el fondo más barato que conoce Aleph (traspasable, si lo marcas). Te dice cuánto comprar de cada uno ahora y cada mes.',
    how: 'Elige un perfil (de «Muy prudente», con un 20 % en acciones, a «Agresivo», con un 100 %), revisa los fondos (puedes cambiar cualquiera) y guárdalo como reparto objetivo de una cartera. Después, en «Objetivos y plan», Aleph te dice cada mes cómo repartir tu aportación para mantener ese reparto.',
    points: [
      'Cuanto más tiempo vayas a tener el dinero sin tocar, más riesgo puedes asumir: las caídas de la bolsa se recuperan con los años, pero no de un mes para otro.',
      'Son los repartos clásicos de la inversión indexada, no una recomendación personal.',
    ],
  },
  fund_valuation: {
    title: '¿Está barato o caro?',
    what: 'Cuánto se paga por los beneficios de las empresas que tiene el fondo. Se mide con el PER del índice que copia: cuántos años de beneficios cuesta comprar esas empresas. Un PER de 20 significa que pagas 20 € por cada euro que ganan al año.',
    how: 'Se compara con lo normal en ese mercado en los últimos ~20 años: más de un 15 % por encima = caro; más de un 15 % por debajo = barato. También con el bono a 10 años: si las empresas ganan poco más de lo que paga un bono, la bolsa apenas compensa su riesgo. Con el tiempo, Aleph también lo comparará con su propia historia.',
    points: [
      'Estar caro no significa que vaya a bajar mañana: un mercado caro puede seguir subiendo años. Lo que sí dice la historia es que, partiendo de precios caros, la rentabilidad de los 10 años siguientes suele ser menor.',
      'Es la valoración del índice (la misma para todos los fondos que lo copian), sacada de un ETF de EE. UU. del mismo índice o, para S&P 500 y España, calculada con las empresas que analiza Aleph.',
      'En bonos, oro y monetarios no hay PER: se muestra lo que rinden.',
    ],
  },
  add_fund: {
    title: 'Añadir un fondo por su ISIN',
    what: 'El ISIN es el código de 12 caracteres que identifica cada fondo o ETF (p. ej. IE00B4L5Y983). Lo encuentras en la ficha del fondo en tu banco o en su folleto (KID).',
    how: 'Escríbelo, elige su categoría y pulsa Añadir: Aleph lo busca, descarga su historia y lo compara con los demás de su categoría.',
  },
  scenarios: {
    title: 'Tu escenario',
    what: 'Tus propios supuestos sobre una empresa y lo que saldría: cuánto crecerán sus ventas, qué margen tendrá y a qué PER cotizará dentro de 5 años. Aleph calcula el precio que tendría entonces, cuánto vale hoy y cuánto ganarías al año comprando al precio actual.',
    how: 'Beneficio final = ventas finales × margen. Precio final = beneficio × PER ÷ acciones. Si ganarías más del 9 % al año, el precio es atractivo para tu escenario; si menos, el precio ya descuenta un futuro mejor que el tuyo. Empieza por los botones Pesimista, Base u Optimista (salen de sus números, del PER de su sector y de lo que esperan los analistas).',
    points: [
      'Guarda tus escenarios con tu tesis: cuando la empresa publique cuentas nuevas, Aleph te dirá si se está cumpliendo (ventas y margen).',
      'Idea de las «narrativas» de Simply Wall St. Sirve para pensar, no para adivinar: lo difícil es acertar los supuestos.',
    ],
  },
  xray: {
    title: 'Rayos X de la cartera',
    what: 'Lo que tienes de verdad: mira dentro de cada fondo y lo suma todo. Así ves en qué empresas, sectores y zonas del mundo está tu dinero, y si dos fondos tienen casi lo mismo.',
    how: 'Por ejemplo, con un fondo mundial y uno del S&P 500, Apple sale dos veces: aquí se suman. Si dos fondos se parecen más de un 70 %, tenerlos juntos no reparte más el riesgo.',
    points: [
      'La fuente gratuita solo publica las 10 mayores empresas de cada fondo: el resto se reparte entre cientos o miles más.',
      'Las zonas del mundo son aproximadas, según el índice que copia cada fondo (el MSCI World tiene ~72 % en EE. UU.).',
    ],
  },
  macro: {
    title: 'Economía (panel macro)',
    what: 'El «tiempo que hace» en la economía: tipos de interés del BCE y de la Reserva Federal, bonos a 10 años, inflación y paro de España, la zona euro y EE. UU., y las bolsas, el euro/dólar, el petróleo, el oro y el «índice del miedo» (VIX). Arriba, lo que dicen todos juntos en frases sencillas.',
    how: 'Pulsa cualquier dato para ver su gráfico grande y qué significa para ti. En tipos e inflación los cambios van en puntos (de 2 % a 2,5 % = +0,5 puntos); en precios, en %. Verde = el cambio suele ser bueno para un inversor; rojo, malo; sin color, depende.',
    points: [
      'Fuentes oficiales y gratuitas: BCE, Eurostat, Reserva Federal de St. Louis (FRED) y Yahoo. Se actualizan cada día.',
      'Ningún dato macro dice cuándo comprar o vender: sirven para entender el entorno y no asustarse sin motivo.',
    ],
  },
  dividend_forecast: {
    title: 'Dividendos previstos',
    what: 'Cuánto cobrarías en un año con lo que tienes hoy, usando el dividendo anual que publica cada empresa.',
    how: 'Es una estimación antes de impuestos: las empresas pueden subir, bajar o quitar el dividendo. Los fondos y ETFs de acumulación no reparten (lo reinvierten).',
  },

  add_company: {
    title: 'Añadir cualquier empresa',
    what: 'Busca cualquier acción del mundo por nombre o ticker y Aleph descarga en el momento sus cuentas, precios y previsiones, y la analiza igual que a las demás (comparándola con todas las que conoce).',
    how: 'Quedan en el grupo «Añadidas por mí» del buscador y se actualizan cada día. Con empresas pequeñas o de bolsas poco conocidas, la fuente puede tener menos datos.',
  },

  // ---------- Carteras ----------
  evolution: {
    title: 'Evolución',
    what: 'Cómo ha cambiado el valor de la cartera con el tiempo, frente al dinero que has ido metiendo.',
    how: 'Si la línea del valor va por encima de la del dinero aportado, vas ganando. La distancia entre las dos es tu ganancia.',
  },
  operations: {
    title: 'Operaciones',
    what: 'Todas las compras, ventas, dividendos y traspasos de la cartera. De aquí salen todos los cálculos (rentabilidad, impuestos…).',
    how: 'Si un número no cuadra, revisa aquí que estén todas las operaciones y con el precio y la comisión correctos.',
  },
  positions: {
    title: 'Posiciones',
    what: 'Lo que tienes ahora: cada inversión con su coste, su valor actual, lo que ganas o pierdes y cuánto pesa en la cartera.',
    how: 'El «peso» dice qué parte de la cartera es cada cosa. La columna de riesgo dice cuánto del riesgo total aporta: a veces algo que pesa poco aporta mucho riesgo.',
  },
  twr: {
    title: 'Rentabilidad (TWR)',
    what: 'Rentabilidad ponderada por tiempo: mide lo bien que lo han hecho tus inversiones, sin que influya cuándo ni cuánto dinero metiste.',
    how: 'Es la cifra justa para compararte con un fondo o un índice, porque ellos tampoco dependen de tus aportaciones.',
    read: (v) => (v >= 0 ? `Tus inversiones han subido un ${p(v)} en el periodo.` : `Tus inversiones han bajado un ${p(-v)} en el periodo.`),
  },
  xirr: {
    title: 'TIR anual (XIRR)',
    what: 'Rentabilidad ponderada por dinero: lo que ha rendido cada euro al año, teniendo en cuenta cuándo lo metiste.',
    how: 'Como referencia, la bolsa mundial ha dado de media un 6-8 % al año a largo plazo. Con menos de un año invertido puede salir exagerada (para bien o para mal).',
    read: (v) =>
      v >= 0.15
        ? `${p(v)} al año: muy alto. Si llevas poco tiempo, es normal que salga exagerado; no esperes que se mantenga.`
        : v >= 0.05
          ? `${p(v)} al año: en línea con lo que suele dar la bolsa a largo plazo.`
          : v >= 0
            ? `${p(v)} al año: positivo pero bajo, parecido a un depósito.`
            : `${p(v)} al año: de momento pierdes. En bolsa es normal tener años negativos.`,
  },
  volatility: {
    title: 'Riesgo (volatilidad)',
    what: 'Cuánto sube y baja la cartera en un año normal (calculado con los últimos 3 años, semana a semana).',
    how: 'Con una volatilidad del 15 %, en un año normal la cartera puede acabar entre un 15 % arriba y un 15 % abajo de lo esperado, y en un año malo bastante más. La bolsa mundial ronda el 15 %; los bonos, el 5 %.',
    read: (v) =>
      v < 0.05
        ? `${p(v)}: muy tranquila, como una cartera de bonos.`
        : v < 0.1
          ? `${p(v)}: moderada, como una cartera mixta.`
          : v < 0.2
            ? `${p(v)}: la de una cartera de bolsa diversificada.`
            : `${p(v)}: alta. Puede tener caídas fuertes; asegúrate de poder aguantarlas.`,
  },
  risk_class: {
    title: 'Nivel de riesgo (1 a 7)',
    what: 'La misma escala que el folleto (KID) de los fondos: 1 = casi sin riesgo, 7 = muy arriesgado. Sale de la volatilidad.',
    how: 'Un fondo de bolsa mundial suele ser un 4; uno de bonos, un 2 o 3; una acción suelta, un 5 o 6.',
    read: (v) => (v <= 2 ? `Nivel ${v}: bajo.` : v <= 4 ? `Nivel ${v}: medio, típico de la bolsa diversificada.` : `Nivel ${v}: alto.`),
  },

  // ---------- Objetivos y plan ----------
  goals: {
    title: 'Objetivos de ahorro',
    what: 'Metas con cantidad y fecha (por ejemplo, 20.000 € en 2030). Aleph calcula cuánto deberías aportar al mes para llegar y si vas a buen ritmo.',
    how: '«Vas bien» si, al ritmo actual y con la rentabilidad esperada, llegarías a tiempo.',
  },
  allocation: {
    title: 'Reparto objetivo',
    what: 'El porcentaje que quieres tener de cada cosa (por ejemplo 80 % bolsa mundial, 20 % bonos) frente al que tienes hoy.',
    how: 'Con el tiempo, lo que más sube pesa más y el reparto se desvía. Más de 5 puntos de diferencia suele ser momento de corregir, mejor aportando que vendiendo (vender paga impuestos).',
  },
  contribution: {
    title: '¿Cómo reparto mi aportación?',
    what: 'Te dice dónde meter el dinero nuevo para acercarte a tu reparto objetivo sin vender nada.',
  },
  simulator: {
    title: 'Simulador',
    what: 'Miles de futuros posibles creados con trozos de la historia real de la bolsa, para ver cuánto podrías tener según lo que aportes y el plazo.',
    how: 'El «caso normal» es la mediana; el malo y el bueno son lo que pasaría en el 10 % de los peores y mejores futuros. Las cifras están en euros de hoy (descontada la inflación).',
  },
  model_portfolios: {
    title: 'Carteras modelo',
    what: 'Tu cartera frente a carteras sencillas y conocidas (por ejemplo, 60 % bolsa y 40 % bonos, o «tres fondos»).',
    how: 'Si una cartera sencilla lo ha hecho igual o mejor con menos riesgo, quizá no merezca la pena complicarse.',
  },

  // ---------- Gastos ----------
  spending_month: {
    title: 'Dónde más gastas este mes',
    what: 'Las categorías en las que más has gastado este mes y cómo van frente a su presupuesto.',
    how: 'La barra llena (o en rojo) indica que ya has llegado o pasado el presupuesto de esa categoría.',
  },
  spending_year: {
    title: 'Últimos 12 meses',
    what: 'Ingresos, gastos y ahorro de cada mes del último año.',
    how: 'La capacidad de ahorro es lo que entra menos lo que sale. Es el dinero que podrías invertir cada mes.',
  },
  categories: {
    title: 'Por categoría',
    what: 'El gasto de cada categoría y su presupuesto. Puedes cambiar los presupuestos y las categorías de cada movimiento.',
  },
  bank: {
    title: 'Conexión con el banco',
    what: 'Lectura oficial de tus movimientos por la vía europea PSD2, a través de Enable Banking. Tú autorizas el acceso en la web de tu banco (solo lectura) y Aleph nunca ve tu contraseña.',
    how: 'El permiso dura unos 6 meses; después hay que renovarlo con un clic.',
  },
  watch_folder: {
    title: 'Carpeta vigilada',
    what: 'Aleph mira tu carpeta de Descargas e importa solo los extractos nuevos del banco o de tus inversiones (MyInvestor/Inversis).',
    how: 'Cada archivo se importa una sola vez, aunque lo dejes en la carpeta.',
  },

  // ---------- Impuestos ----------
  tax_summary: {
    title: 'Resumen del año',
    what: 'La base del ahorro de tu declaración: ganancias y pérdidas por ventas, dividendos, compensaciones y la cuota estimada.',
    how: 'La base del ahorro paga un 19 % hasta 6.000 €, un 21 % hasta 50.000 €, y más a partir de ahí. Las retenciones de los dividendos ya pagadas se restan.',
  },
  sales: {
    title: 'Ventas',
    what: 'Cada venta con lo que te costó (por FIFO), lo que sacaste y la ganancia o pérdida que declaras.',
    how: 'Una pérdida «aplazada» es de la regla de los dos meses: se podrá usar cuando vendas lo que recompraste.',
  },
  dividends: {
    title: 'Dividendos',
    what: 'Los dividendos cobrados, con lo que te retuvieron. Los extranjeros pueden tener retención en su país (doble imposición), que en parte se recupera en la renta.',
  },
  transfers: {
    title: 'Traspasos',
    what: 'Cambios de un fondo a otro sin pasar por tu cuenta: no pagan impuestos. La ganancia se «hereda» y se paga cuando vendas de verdad.',
  },
  if_sold: {
    title: 'Si vendieras hoy',
    what: 'Lo que ganarías o perderías si vendieras hoy cada posición, y si alguna pérdida quedaría aplazada por haber comprado hace poco.',
  },
  sale_simulator: {
    title: 'Simulador de venta',
    what: 'Cuántos impuestos más pagarías este año si vendieras una cantidad concreta hoy.',
    how: 'Útil para decidir cuánto vender: a veces vender un poco en un año y otro poco al siguiente paga menos.',
  },
  prior_losses: {
    title: 'Pérdidas de años anteriores',
    what: 'Pérdidas de antes de usar Aleph que todavía puedes restar de tus ganancias (durante 4 años).',
  },

  // ---------- Empresas ----------
  conclusions: {
    title: 'Conclusiones',
    what: 'El resumen de la empresa: cuánto podría valer (valor justo), cómo de sólida es (salud), el copo de nieve con sus cinco puntos fuertes o débiles y las frases a favor y en contra.',
    how: 'Es una forma rápida de entenderla, no una recomendación. En el Laboratorio verás que el valor justo no ha acertado la rentabilidad del año siguiente.',
  },
  fair_value: {
    title: 'Valor justo',
    what: 'Lo que podría valer cada acción según varios modelos: caja futura descontada (DCF), su PER histórico, el PER y el EV/EBITDA de su sector y el precio objetivo de los analistas. Es la mediana de todos.',
    how: 'Más de un 20 % por encima del precio = «infravalorada»; más de un 20 % por debajo = «sobrevalorada». Si los modelos están muy separados entre sí (rango ancho), la estimación es poco fiable.',
    read: (v) =>
      v > 0.2
        ? `El valor justo está un ${p(v, 0)} por encima del precio: según sus números parece barata. Puede tener motivos para estarlo.`
        : v < -0.2
          ? `El valor justo está un ${p(-v, 0)} por debajo del precio: según sus números parece cara. El mercado puede estar pagando por un crecimiento que los modelos no ven.`
          : `Está cerca de su valor justo (${v >= 0 ? '+' : ''}${p(v, 0)}): ni cara ni barata según sus números.`,
  },
  health: {
    title: 'Salud financiera',
    what: 'Nota de 1 a 5 sobre la solidez de la empresa: deuda, liquidez, calidad de la caja, riesgo de quiebra (Altman) y si mejora o empeora (Piotroski).',
    read: (v) =>
      v >= 4
        ? `${n(v)} de 5: sólida.`
        : v >= 3
          ? `${n(v)} de 5: aceptable, con algún punto débil.`
          : `${n(v)} de 5: débil. Revisa sus puntos débiles antes de fiarte.`,
  },
  snowflake: {
    title: 'Copo de nieve',
    what: 'Cinco ejes (valoración, futuro, trayectoria, salud y dividendo), cada uno de 0 a 6 según cuántas comprobaciones supera. Cuanto más grande y redondo, mejor en conjunto.',
  },
  peers: {
    title: 'Frente a sus rivales',
    what: 'La empresa al lado de las de su sector de tamaño parecido, con las mismas cifras.',
    how: 'Un ratio solo dice algo comparado: un PER de 15 es caro para un banco y barato para una tecnológica.',
  },
  factors: {
    title: 'Puntuación por factores',
    what: 'Cómo queda la empresa frente a las demás en cada «factor» (valor, calidad, crecimiento, salud, momento, dividendo…), de 0 a 100.',
    how: '100 = la mejor del grupo, 50 = en la media, 0 = la peor. Cada barra de dentro es una métrica concreta.',
    read: (v) => (v >= 70 ? `${Math.round(v)}: de las mejores.` : v >= 40 ? `${Math.round(v)}: en la media.` : `${Math.round(v)}: de las peores.`),
  },
  metrics: {
    title: 'Métricas',
    what: 'Los ratios de la empresa calculados por Aleph con sus últimas cuentas y el precio actual, junto a la mediana de su sector.',
    how: 'Pulsa el «?» de cada métrica para ver qué significa y cómo sale esta empresa frente a su sector.',
  },
  scores: {
    title: 'Piotroski, Altman y Beneish',
    what: 'Tres puntuaciones clásicas: Piotroski (0-9) dice si la empresa mejora; Altman Z, su riesgo de quiebra; Beneish M, si hay señales de que maquille los beneficios.',
  },
  estimates: {
    title: 'Lo que esperan los analistas',
    what: 'Las previsiones de beneficio por acción y de ventas para este ejercicio y el siguiente, cómo han cambiado en 30 y 90 días, cuántos analistas las han subido o bajado y las próximas fechas de la empresa (resultados y dividendo).',
    how: 'Lo importante no es tanto la previsión en sí como su dirección: si los analistas la van subiendo (revisiones al alza), suele ser buena señal; si la bajan, mala. Es el factor «Revisiones» del buscador.',
  },
  insiders: {
    title: 'Directivos',
    what: 'Las compras y ventas de acciones de la propia empresa por sus directivos y consejeros, y las recompras de la empresa.',
    how: 'Fíjate en las compras: los directivos conocen su empresa mejor que nadie y compran cuando creen que va a subir. Las ventas dicen menos (pueden ser por impuestos o gastos personales). Si un directivo compra algo que tienes o sigues, te llega una alerta.',
  },
  analysts: {
    title: 'Analistas',
    what: 'Las recomendaciones y precios objetivo de los analistas que siguen la empresa.',
    how: 'Con menos de 3 analistas la opinión es poco representativa. Los analistas suelen ser optimistas: tómalo como una opinión más.',
  },
  accounts: {
    title: 'Cuentas anuales',
    what: 'Las cifras de cada año: ventas, beneficios, caja, deuda… De aquí salen todos los ratios.',
  },
  reliability: {
    title: 'Fiabilidad de los datos',
    what: 'Cuánto puedes fiarte del análisis: si hay suficientes datos y años, y si las cifras de Yahoo coinciden con el informe oficial de la empresa.',
  },
  company_news: {
    title: 'Noticias',
    what: 'Noticias de los últimos 3 meses sobre la empresa, con el tono (buena o mala) que les da la IA.',
  },

  thesis: {
    title: 'Prueba de la tesis',
    what: 'Cuando se dice que una empresa «es buena», diez preguntas para comprobar si sus números lo respaldan: si genera dinero de verdad, quién paga su crecimiento, su deuda, su liquidez, el riesgo de quiebra, posibles maquillajes contables, si el precio ya descuenta un futuro perfecto, si los ratios son fiables y si hay analistas que la sigan.',
    how: 'El veredicto resume las respuestas: «Números sólidos», «Mixta», «Empresa de historia» (la cotización va muy por delante de los números: compras una promesa) o «Señales de peligro» (fallan varias cosas importantes a la vez). No dice si comprar o no: dice qué preguntas hacerse antes.',
    points: [
      'Nació de analizar Amper y Nextil, dos empresas de las que se decía que eran buenas inversiones.',
      'Una empresa puede subir en bolsa aunque falle la prueba (y al revés): mide los números, no el futuro.',
    ],
  },

  moat: {
    title: 'Foso y estrellas',
    what: 'El «foso» es la ventaja que protege a una empresa de sus competidores (marca, patentes, costes más bajos, clientes que no se pueden ir fácilmente…), como el foso de un castillo. Se nota en los números: gana mucho más de lo que le cuesta su capital y lo mantiene año tras año. Las estrellas (1 a 5) dicen lo barata que está frente a su valor justo.',
    how: 'Foso amplio: rentabilidad sobre el capital (ROIC; en bancos, ROE) mediana del 15 % o más, casi todos los años por encima del 10 %, sin perder margen ni ventas. Estrecho: mediana del 10 % o más. Las estrellas exigen más descuento cuanto más difícil es estimar el valor (incertidumbre): 5 estrellas si cotiza un 20 % por debajo de su valor justo con incertidumbre baja, un 30 % con media, un 40 % con alta y un 55 % con muy alta.',
    points: [
      'Idea de Morningstar; ellos deciden el foso con analistas que estudian cada negocio. Aquí sale solo de los números (normalmente 4-5 años de cuentas).',
      'En el Laboratorio (experimento 9) las estrellas no han servido para elegir, y el foso es prometedor pero con pocos años de prueba: por eso no cuentan en los rankings.',
      'Más estrellas = más barata. Foso amplio es mejor que estrecho, y estrecho mejor que ninguno.',
    ],
  },

  // ---------- Fondos ----------
  funds_table: {
    title: 'Tabla de fondos',
    what: 'Cada fondo con su comisión, rentabilidades, riesgo, peor caída y coste real frente al índice que copia.',
    how: 'Pulsa en una fila para ver la ficha; marca varios para compararlos.',
  },
  ter: {
    title: 'Comisión (TER)',
    what: 'Lo que el fondo te cobra cada año por gestionarlo, como porcentaje de lo que tienes. Se descuenta solo del valor del fondo.',
    how: 'En fondos indexados, por debajo del 0,20 % es barato; por encima del 0,50 % es caro.',
    read: (v) =>
      v <= 0.002 ? `${p(v, 2)}: barato.` : v <= 0.005 ? `${p(v, 2)}: normal.` : `${p(v, 2)}: caro para un indexado.`,
  },
  real_cost: {
    title: 'Coste real',
    what: 'Lo que te cuesta el fondo de verdad cada año: lo que se queda por detrás de un ETF que copia su mismo índice, más la comisión de ese ETF. Recoge la comisión (TER) y todos los costes ocultos.',
    how: 'Más bajo es mejor. Un buen fondo indexado mundial cuesta entre un 0,1 % y un 0,3 % al año. Si el fondo tiene menos de 2 años de historia o se mueve distinto de la referencia (⚠), se muestra su comisión.',
    read: (v) =>
      v <= 0.003
        ? `Te cuesta un ${p(v, 2)} al año: muy barato.`
        : v <= 0.006
          ? `Te cuesta un ${p(v, 2)} al año: razonable.`
          : `Te cuesta un ${p(v, 2)} al año: caro para un indexado.`,
  },
  max_drawdown: {
    title: 'Peor caída',
    what: 'La mayor caída desde un máximo en toda su historia.',
    how: 'Pregúntate si aguantarías ver tu dinero caer eso sin vender. La bolsa mundial cayó cerca de un 55 % en 2008-2009.',
    read: (v) => `Llegó a caer un ${p(Math.abs(v), 0)} desde su máximo.`,
  },
  sharpe: {
    title: 'Sharpe',
    what: 'Rentabilidad extra sobre un depósito (el tipo del BCE) por cada unidad de riesgo.',
    how: 'Por encima de 1 es muy bueno, entre 0,5 y 1 aceptable, por debajo de 0,5 flojo.',
    read: (v) => (v >= 1 ? `${n(v, 2)}: muy bueno.` : v >= 0.5 ? `${n(v, 2)}: aceptable.` : `${n(v, 2)}: flojo para el riesgo que tiene.`),
  },
  correlation: {
    title: 'Correlación',
    what: 'Si dos fondos se mueven a la vez. 1 = idénticos, 0 = sin relación, −1 = al revés.',
    how: 'Combinar fondos con correlación alta (más de 0,9) apenas diversifica: es casi lo mismo dos veces.',
  },
  costs: {
    title: 'Costes',
    what: 'Lo que te cuesta la comisión con los años, porque se cobra cada año sobre todo lo que tienes (también sobre lo ganado).',
  },
  fund_holdings: {
    title: 'Principales posiciones',
    what: 'Las empresas o bonos en los que más invierte el fondo y su peso.',
  },
  fund_years: {
    title: 'Año a año',
    what: 'La rentabilidad de cada año natural, para ver los años buenos y malos.',
  },

  // ---------- Laboratorio ----------
  ic: {
    title: 'Coeficiente de información (IC)',
    what: 'Cómo de bien ordena una puntuación las rentabilidades futuras. 0 = no sirve; 0,05-0,10 ya se considera útil en gestión profesional; por encima de 0,2 es sospechosamente bueno.',
    read: (v) => (v >= 0.05 ? `${n(v, 3)}: útil.` : v > -0.05 ? `${n(v, 3)}: no sirve para predecir.` : `${n(v, 3)}: funciona al revés.`),
  },

  // ---------- Alertas ----------
  reports: {
    title: 'Informes mensuales',
    what: 'Un PDF a principios de cada mes con cómo han ido tus carteras, las alertas y los cambios importantes.',
  },
  excel: {
    title: 'Excel',
    what: 'Una hoja de cálculo con todo (lo que tienes, cómo avanza, operaciones, impuestos y gastos) que se rehace sola después de cada cambio y cada tarde.',
  },
} satisfies Record<string, HelpEntry>

export type HelpTopic = keyof typeof HELP_DATA
export const HELP: Record<HelpTopic, HelpEntry> = HELP_DATA

// ---------- Métricas de empresas: interpretación frente al sector ----------

const THRESHOLDS: Record<string, (v: number) => string | null> = {
  pe: (v) => (v <= 0 ? 'Negativo: la empresa pierde dinero.' : v < 10 ? 'Bajo: barata respecto a sus beneficios (o el mercado duda de ellos).' : v < 20 ? 'Normal.' : v < 35 ? 'Alto: el mercado espera crecimiento.' : 'Muy alto: hace falta mucho crecimiento para justificarlo.'),
  ev_to_ebitda: (v) => (v < 6 ? 'Bajo.' : v < 12 ? 'Normal.' : 'Alto.'),
  price_to_book: (v) => (v < 1 ? 'Cotiza por debajo de lo que vale su patrimonio en libros.' : v < 3 ? 'Normal.' : 'Alto: el mercado valora mucho lo que no está en el balance (marca, tecnología…).'),
  dividend_yield: (v) => (v === 0 ? 'No reparte dividendo.' : v < 0.02 ? 'Bajo.' : v < 0.05 ? 'Normal.' : v < 0.08 ? 'Alto.' : 'Muy alto: comprueba que pueda mantenerlo.'),
  roe: (v) => (v < 0.05 ? 'Bajo: saca poco del dinero de sus accionistas.' : v < 0.15 ? 'Correcto.' : 'Alto: muy rentable (comprueba que no sea por mucha deuda).'),
  roic: (v) => (v < 0.06 ? 'Bajo: quizá no cubre lo que le cuesta el dinero.' : v < 0.15 ? 'Correcto.' : 'Alto: señal de un buen negocio.'),
  net_debt_to_ebitda: (v) => (v < 0 ? 'Tiene más caja que deuda.' : v < 2 ? 'Deuda cómoda.' : v < 4 ? 'Deuda considerable.' : 'Mucha deuda para lo que gana.'),
  interest_coverage: (v) => (v < 1.5 ? 'Apenas cubre los intereses: riesgo.' : v < 5 ? 'Los cubre.' : 'Los cubre con holgura.'),
  current_ratio: (v) => (v < 1 ? 'Debe a corto plazo más de lo que tiene a corto plazo.' : v < 2 ? 'Correcto.' : 'Mucha liquidez.'),
  piotroski: (v) => (v >= 7 ? 'Alto: la empresa mejora en casi todo.' : v >= 4 ? 'Medio.' : 'Bajo: empeora.'),
  altman_z: (v) => (v < 1.8 ? 'Zona de riesgo de quiebra.' : v < 3 ? 'Zona gris.' : 'Zona segura.'),
  fcf_yield: (v) => (v < 0 ? 'Quema caja.' : v < 0.03 ? 'Bajo.' : v < 0.07 ? 'Normal.' : 'Alto: genera mucha caja para lo que cuesta.'),
}

/** «Tu dato» de una métrica: umbral típico y comparación con la mediana de su sector. */
export function readMetric(
  key: string,
  value: number | null | undefined,
  sector: number | null | undefined,
  better: 'high' | 'low' | null | undefined,
  formatted: (v: number) => string,
): string | null {
  if (value === null || value === undefined || Number.isNaN(value)) return 'Sin dato para esta empresa.'
  const parts = [THRESHOLDS[key]?.(value)]
  if (sector !== null && sector !== undefined && sector !== 0 && better) {
    const diff = (value - sector) / Math.abs(sector)
    if (Math.abs(diff) < 0.1) parts.push(`Parecido a la mediana de su sector (${formatted(sector)}).`)
    else {
      const good = (diff > 0) === (better === 'high')
      parts.push(`${good ? 'Mejor' : 'Peor'} que la mediana de su sector (${formatted(sector)}).`)
    }
  }
  const text = parts.filter(Boolean).join(' ')
  return `${formatted(value)}. ${text}`.trim()
}

// ---------- Guía de Aleph: dónde está cada cosa y cómo se agrupa ----------

/** Dónde encontrar cada apartado en la app. */
export const WHERE: Partial<Record<HelpTopic, string>> = {
  home: 'Menú → Inicio',
  portfolios: 'Menú → Carteras',
  planning: 'Menú → Objetivos y plan',
  expenses: 'Menú → Gastos',
  tax: 'Menú → Impuestos',
  calendar: 'Menú → Calendario',
  macro: 'Menú → Economía',
  strategies: 'Menú → Estrategias',
  heatmap: 'Menú → Mapa',
  wealth: 'Menú → Patrimonio',
  mobile_notify: 'Ajustes (rueda de arriba a la derecha) → Avisos en el móvil',
  screens: 'Empresas → debajo de los filtros: «Filtros avanzados»',
  technical: 'Empresas → ficha → debajo del gráfico de precio (y en Precios)',
  fund_picks: 'Fondos y ETFs → arriba del todo',
  builder: 'Fondos y ETFs → arriba: «Constructor de cartera»',
  fund_valuation: 'Fondos y ETFs → columna «¿Precio?» y botón «Ficha» de cada fondo',
  add_fund: 'Fondos y ETFs → al final: «¿No está el que buscas?»',
  scenarios: 'Empresas → abre una empresa → Tu escenario (debajo de Foso y estrellas)',
  xray: 'Carteras → abre una cartera → Rayos X (debajo de tus inversiones)',
  dividend_forecast: 'Calendario → Tus dividendos previstos',
  analysis: 'Menú → Empresas',
  add_company: 'Empresas → «¿No está la que buscas?» (arriba)',
  rankings: 'Menú → Rankings',
  comparator: 'Menú → Comparador (o marca la casilla «Comparar» en Rankings o en Fondos)',
  funds: 'Menú → Fondos',
  market: 'Menú → Precios',
  news: 'Menú → Noticias',
  lab: 'Menú → Laboratorio',
  alerts: 'Menú → Alertas',
  evolution: 'Carteras → elige una cartera → Evolución',
  operations: 'Carteras → elige una cartera → Operaciones',
  positions: 'Carteras → elige una cartera → Posiciones',
  twr: 'Carteras → cifras de arriba → Rentabilidad',
  xirr: 'Carteras → cifras de arriba → TIR anual',
  volatility: 'Carteras → cifras de arriba → Riesgo; y Fondos → columna Volatilidad',
  risk_class: 'Carteras → Posiciones → columna Riesgo; y Fondos → columna Riesgo',
  goals: 'Objetivos y plan → Objetivos de ahorro (y su tarjeta en Inicio)',
  allocation: 'Objetivos y plan → Reparto actual frente al objetivo',
  contribution: 'Objetivos y plan → ¿Cómo reparto mi aportación?',
  simulator: 'Objetivos y plan → Simulador',
  model_portfolios: 'Carteras → Compárate con carteras modelo',
  spending_month: 'Gastos → Dónde más gastas este mes',
  spending_year: 'Gastos → Últimos 12 meses',
  categories: 'Gastos → Por categoría',
  bank: 'Gastos → Conexión con el banco (abajo)',
  watch_folder: 'Gastos → Conexión con el banco → Carpeta vigilada',
  tax_summary: 'Impuestos → arriba (elige año o mes)',
  sales: 'Impuestos → Ventas',
  dividends: 'Impuestos → Dividendos',
  transfers: 'Impuestos → Traspasos',
  if_sold: 'Impuestos → Si vendieras hoy',
  sale_simulator: 'Impuestos → Simulador de venta',
  prior_losses: 'Impuestos → Pérdidas de años anteriores',
  conclusions: 'Empresas → abre una empresa → Conclusiones',
  thesis: 'Empresas → abre una empresa → Prueba de la tesis (debajo de Conclusiones)',
  moat: 'Empresas → abre una empresa → Foso y estrellas (debajo de la Prueba de la tesis)',
  fair_value: 'Empresas → columna Valor justo; y en la ficha → Conclusiones',
  health: 'Empresas → columna Salud; y en la ficha → Conclusiones',
  snowflake: 'Empresas → ficha → Conclusiones (el dibujo de cinco puntas)',
  peers: 'Empresas → ficha → Frente a sus rivales',
  factors: 'Empresas → ficha → Puntuación por factores',
  metrics: 'Empresas → ficha → Métricas',
  scores: 'Empresas → ficha → debajo de Métricas',
  analysts: 'Empresas → ficha → Analistas',
  insiders: 'Empresas → ficha → Directivos (debajo de Analistas)',
  estimates: 'Empresas → ficha → Analistas → Lo que esperan',
  accounts: 'Empresas → ficha → Cuentas anuales',
  reliability: 'Empresas → ficha → Fiabilidad de los datos (arriba)',
  company_news: 'Empresas → ficha → Noticias',
  funds_table: 'Fondos → tabla',
  ter: 'Fondos → columna Comisión; y en la ficha del fondo → Costes',
  real_cost: 'Fondos → columna Coste real',
  max_drawdown: 'Fondos → columna Peor caída',
  sharpe: 'Fondos → columna Sharpe',
  correlation: 'Fondos → marca varios → Comparar → Correlación',
  costs: 'Fondos → abre un fondo → Costes',
  fund_holdings: 'Fondos → abre un fondo → Principales posiciones',
  fund_years: 'Fondos → abre un fondo → Año a año',
  ic: 'Laboratorio → experimentos 6 y 7',
  reports: 'Alertas → Informes mensuales',
  excel: 'Inicio → tarjeta Excel',
}

export const GUIDE_GROUPS: { title: string; topics: HelpTopic[] }[] = [
  { title: 'Secciones de la app', topics: ['home', 'portfolios', 'wealth', 'planning', 'expenses', 'tax', 'calendar', 'dividend_forecast', 'rankings', 'comparator', 'analysis', 'heatmap', 'funds', 'market', 'macro', 'news', 'strategies', 'lab', 'alerts', 'mobile_notify'] },
  { title: 'Carteras', topics: ['evolution', 'operations', 'positions', 'twr', 'xirr', 'volatility', 'risk_class', 'xray', 'model_portfolios'] },
  { title: 'Objetivos y plan', topics: ['goals', 'allocation', 'contribution', 'simulator'] },
  { title: 'Gastos y banco', topics: ['spending_month', 'spending_year', 'categories', 'bank', 'watch_folder', 'excel'] },
  { title: 'Impuestos', topics: ['tax_summary', 'sales', 'dividends', 'transfers', 'if_sold', 'sale_simulator', 'prior_losses'] },
  { title: 'Fondos', topics: ['builder', 'fund_picks', 'fund_valuation', 'add_fund', 'funds_table', 'ter', 'real_cost', 'max_drawdown', 'sharpe', 'correlation', 'costs', 'fund_holdings', 'fund_years'] },
  { title: 'Empresas', topics: ['add_company', 'screens', 'conclusions', 'thesis', 'moat', 'scenarios', 'fair_value', 'health', 'snowflake', 'peers', 'factors', 'metrics', 'scores', 'analysts', 'estimates', 'insiders', 'accounts', 'reliability', 'company_news', 'technical'] },
  { title: 'Laboratorio y alertas', topics: ['ic', 'reports'] },
]
