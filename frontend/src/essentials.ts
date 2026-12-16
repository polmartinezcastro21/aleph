/** Lo esencial de cada cifra: qué es en una frase, si más es mejor y un ejemplo con números.
 *  Lo usan los botones «?» y la Guía de Aleph, encima de la explicación larga. */

export type Direction = 'high' | 'low' | 'depends'

export type Essentials = {
  /** Explicación en una frase, como se lo dirías a un amigo. */
  simple: string
  /** ¿Más es mejor? */
  better?: Direction
  betterNote?: string
  example?: string
}

export const DIRECTION_LABEL: Record<Direction, string> = {
  high: '↑ Cuanto más alto, mejor',
  low: '↓ Cuanto más bajo, mejor',
  depends: '↕ Ni mejor ni peor: depende',
}

/** Por tema de la ayuda (help.ts). */
export const ESSENTIALS: Record<string, Essentials> = {
  twr: {
    simple: 'Cuánto han ganado tus inversiones, sin importar cuándo metiste el dinero.',
    better: 'high',
    example: 'Metes 1.000 €, suben a 1.100 € y luego añades otros 1.000 €: tu TWR es +10 %, aunque ahora tengas 2.100 €.',
  },
  xirr: {
    simple: 'Lo que ha rendido cada euro que has metido, al año.',
    better: 'high',
    example: 'Un 7 % es como si tu dinero hubiera estado en una cuenta que paga un 7 % al año.',
  },
  volatility: {
    simple: 'Cuánto se mueve el precio arriba y abajo: la medida del «susto».',
    better: 'low',
    betterNote: 'Menos es más tranquilo, pero lo que nunca se mueve suele ganar poco.',
    example: 'Con un 15 % y una ganancia esperada del 7 %, lo normal en un año es acabar entre −8 % y +22 %.',
  },
  risk_class: {
    simple: 'El riesgo resumido en un número: del 1 (casi nada) al 7 (mucho).',
    better: 'low',
    betterNote: 'Más bajo = más tranquilo, pero también menos ganancia esperada.',
    example: 'Un depósito sería un 1; un fondo de bolsa mundial, un 4; una acción suelta, un 5 o 6.',
  },
  fair_value: {
    simple: 'Lo que «debería» valer la acción según sus números, frente a lo que cuesta.',
    better: 'high',
    betterNote: 'Positivo = parece barata. Barata no significa que vaya a subir pronto.',
    example: 'Cuesta 10 € y su valor justo es 13 €: +30 %, los modelos creen que vale un 30 % más.',
  },
  health: {
    simple: 'Nota de 1 a 5 de lo sana que está la empresa por dentro.',
    better: 'high',
    example: 'Un 5: poca deuda, mucha caja y beneficios que mejoran. Un 1: riesgo de apuros.',
  },
  factors: {
    simple: 'En qué puesto queda la empresa frente a las demás, de 0 a 100.',
    better: 'high',
    example: 'Un 80 en «Valor» = es más barata que el 80 % de las empresas.',
  },
  ter: {
    simple: 'Lo que el fondo te cobra cada año por gestionarlo.',
    better: 'low',
    example: 'Con 10.000 € y un 0,20 %, pagas 20 € al año. No ves el recibo: se descuenta del valor.',
  },
  real_cost: {
    simple: 'Lo que te cuesta el fondo de verdad cada año (comisión y costes ocultos).',
    better: 'low',
    betterNote: 'Cuanto más bajo, mejor: es dinero que no se queda en tu bolsillo.',
    example: '0,15 %: si el índice gana un 10 %, el fondo gana un 9,85 %.',
  },
  max_drawdown: {
    simple: 'Lo máximo que llegó a caer desde su punto más alto.',
    better: 'high',
    betterNote: 'Es negativo: cuanto más cerca de 0, menos ha llegado a caer.',
    example: '−35 %: quien compró en el máximo llegó a ver sus 1.000 € convertidos en 650 €.',
  },
  sharpe: {
    simple: 'Cuánto gana por cada unidad de riesgo que corre.',
    better: 'high',
    example: 'Dos fondos ganan un 8 %: el que se mueve la mitad tiene el doble de Sharpe. Es más «eficiente».',
  },
  correlation: {
    simple: 'Si dos inversiones suben y bajan a la vez.',
    better: 'low',
    betterNote: 'Para diversificar interesa baja: cuando una cae, la otra no tanto.',
    example: '0,98 entre dos fondos = son casi lo mismo; 0,5 = se complementan.',
  },
  ic: {
    simple: 'Si una puntuación habría acertado qué iba a ir mejor.',
    better: 'high',
    example: '0 = como tirar una moneda; 0,10 = útil; 0,30 = demasiado bueno para ser verdad.',
  },
  rankings: {
    simple: 'Una lista ordenada según lo que tú buscas: crecer, equilibrio o seguridad.',
    better: 'high',
    betterNote: 'La nota de 0 a 100 dice cómo lo ha hecho frente a las demás, no lo que hará.',
    example: 'Un 90 en «Lo más seguro» = está entre las que menos se mueven y menos han caído.',
  },
}

/** Por métrica de empresa (las claves de backend/app/analysis/definitions.py). */
export const METRIC_ESSENTIALS: Record<string, Essentials> = {
  pe: { simple: 'Cuántos años de beneficios pagas al comprar la empresa.', better: 'low', betterNote: 'Bajo = barata… o el mercado cree que sus beneficios van a bajar.', example: 'PER 15: gana 1 € por acción y cuesta 15 €; tardarías 15 años en recuperarlo con sus beneficios.' },
  earnings_yield: { simple: 'El PER al revés: lo que gana la empresa sobre lo que cuesta.', better: 'high', example: '6 % = por cada 100 € de precio, gana 6 € al año.' },
  price_to_book: { simple: 'Cuánto pagas frente a lo que tiene la empresa en su balance.', better: 'low', betterNote: 'Bajo puede ser ganga o señal de problemas; en tecnológicas siempre es alto.', example: '1,0 = pagas lo que dicen sus libros; 3,0 = pagas el triple.' },
  price_to_sales: { simple: 'Cuánto pagas por cada euro que vende.', better: 'low', example: '2× = la empresa vale el doble de lo que vende en un año.' },
  ev_to_ebitda: { simple: 'Lo que cuesta la empresa entera (con su deuda) frente a lo que gana su negocio.', better: 'low', example: '8× = comprarla entera, deuda incluida, equivale a 8 años de beneficio de explotación.' },
  fcf_yield: { simple: 'El dinero que le sobra cada año frente a lo que cuesta.', better: 'high', example: '5 % = por cada 100 € de precio, genera 5 € libres para repartir o reinvertir.' },
  dividend_yield: { simple: 'Lo que te paga cada año en dividendos sobre su precio.', better: 'high', betterNote: 'Mejor si lo puede mantener: uno altísimo a veces avisa de problemas.', example: '4 % = con 1.000 € cobras unos 40 € al año (antes de impuestos).' },
  roe: { simple: 'Lo que gana con el dinero de sus accionistas.', better: 'high', betterNote: 'Con mucha deuda sale inflado: mira también el ROIC.', example: '15 % = por cada 100 € de los dueños, gana 15 € al año.' },
  roa: { simple: 'Lo que gana sobre todo lo que tiene (fábricas, tiendas, caja…).', better: 'high', example: '5 % = por cada 100 € de activos, gana 5 €.' },
  roic: { simple: 'Lo que gana con todo el dinero metido en el negocio. La mejor medida de un buen negocio.', better: 'high', example: '20 % = cada 100 € invertidos en el negocio le devuelven 20 € al año.' },
  gross_margin: { simple: 'Lo que le queda de cada venta tras pagar el producto.', better: 'high', example: '60 % = vende por 100 € algo que le cuesta 40 €.' },
  operating_margin: { simple: 'Lo que le queda de cada venta tras todos los gastos del negocio.', better: 'high', example: '20 % = de cada 100 € vendidos, 20 € son beneficio del negocio.' },
  net_margin: { simple: 'Lo que le queda de cada venta como beneficio final.', better: 'high', example: '10 % = de cada 100 € vendidos, gana 10 € limpios.' },
  fcf_margin: { simple: 'El dinero que de verdad le sobra de cada venta.', better: 'high', example: '12 % = de cada 100 € vendidos, le quedan 12 € en el bolsillo.' },
  revenue_growth: { simple: 'Cuánto han crecido sus ventas el último año.', better: 'high', example: '+8 % = vendió un 8 % más que el año anterior.' },
  revenue_cagr: { simple: 'Cuánto crecen sus ventas cada año, de media.', better: 'high', example: '+6 % al año durante 4 años = un 26 % más en total.' },
  net_income_growth: { simple: 'Cuánto ha crecido su beneficio el último año.', better: 'high', betterNote: 'Salta mucho de un año a otro: mira también el de las ventas.' },
  debt_to_equity: { simple: 'Cuánta deuda tiene por cada euro de sus accionistas.', better: 'low', example: '0,5 = debe 50 céntimos por cada euro que es de sus dueños.' },
  net_debt_to_ebitda: { simple: 'Cuántos años tardaría en pagar su deuda con lo que gana su negocio.', better: 'low', betterNote: 'Negativo = tiene más caja que deuda (lo mejor).', example: '2× = con dos años de beneficio pagaría toda su deuda.' },
  interest_coverage: { simple: 'Cuántas veces puede pagar los intereses de su deuda con lo que gana.', better: 'high', example: '10× = gana diez veces lo que paga de intereses: va sobrada.' },
  current_ratio: { simple: 'Si puede pagar lo que debe este año con lo que tiene a mano.', better: 'high', betterNote: 'Por encima de 1 es lo normal; muy alto puede ser dinero parado.', example: '1,5 = tiene 1,5 € a corto plazo por cada euro que debe a corto plazo.' },
  fcf_to_net_income: { simple: 'Si el beneficio que anuncia llega de verdad en dinero.', better: 'high', example: '1,0 = cada euro de beneficio entra en caja; 0,5 = solo la mitad.' },
  share_dilution: { simple: 'Cuánto ha aumentado el número de acciones.', better: 'low', betterNote: 'Si sube, tu trozo de la empresa se hace más pequeño.', example: '+5 % = hay un 5 % más de acciones: cada una es un poco menos de la empresa.' },
  piotroski: { simple: 'Nota de 0 a 9: en cuántas cosas ha mejorado frente al año anterior.', better: 'high', example: '8/9 = mejora en casi todo; 2/9 = empeora en casi todo.' },
  altman_z: { simple: 'El riesgo de quiebra en los próximos dos años.', better: 'high', betterNote: 'Por debajo de 1,8 hay riesgo; por encima de 3, zona segura.' },
  revenue_q_yoy: { simple: 'Cuánto han crecido las ventas del último trimestre frente al mismo trimestre del año pasado.', better: 'high', betterNote: 'Dice cómo va la empresa ahora; las cuentas anuales pueden tener casi un año.', example: '+9 % = este trimestre ha vendido un 9 % más que hace un año.' },
  net_income_q_yoy: { simple: 'Cuánto ha crecido el beneficio del último trimestre frente al mismo trimestre del año pasado.', better: 'high', betterNote: 'Un solo trimestre puede tener cosas extraordinarias: compáralo con la tendencia.' },
  pe_ttm: { simple: 'El PER con el beneficio de los cuatro últimos trimestres: más actual que el anual.', better: 'low', example: 'PER 15 = pagas 15 veces lo que ha ganado en los últimos 12 meses.' },
  fcf_yield_ttm: { simple: 'El dinero que le ha sobrado en los últimos 12 meses frente a lo que cuesta.', better: 'high' },
  forward_pe: { simple: 'El PER con el beneficio que esperan los analistas para el año que viene.', better: 'low', betterNote: 'Si es mucho más bajo que el PER actual, esperan que el beneficio crezca mucho (si no llega, el «barato» desaparece).', example: 'PER esperado 12 = pagas 12 veces lo que esperan que gane el año que viene.' },
  eps_growth_next: { simple: 'Cuánto esperan los analistas que crezca el beneficio por acción el año que viene.', better: 'high' },
  revenue_growth_next: { simple: 'Cuánto esperan los analistas que crezcan las ventas el año que viene.', better: 'high' },
  eps_revision_30d: { simple: 'Cuánto han cambiado los analistas su previsión de beneficio en el último mes.', better: 'high', betterNote: 'Revisiones al alza suelen anticipar buenas noticias; a la baja, malas.', example: '+3 % = hace un mes esperaban 2,00 € por acción y ahora 2,06 €.' },
  eps_revision_90d: { simple: 'Lo mismo en los últimos tres meses: más estable que la de un mes.', better: 'high' },
  revision_breadth: { simple: 'De los analistas que la siguen, cuántos han subido su previsión menos cuántos la han bajado.', better: 'high', example: '+50 % = de cada 10 analistas, 5 más la han subido que bajado en el último mes.' },
  rote: { simple: 'Lo que gana el banco por cada 100 € de su patrimonio «real» (sin fondos de comercio). Es la cifra estrella para comparar bancos.', better: 'high', example: 'ROTE 15 %: por cada 100 € de patrimonio tangible, gana 15 € al año. Más del 12 % es muy bueno; menos del 8 %, flojo.' },
  bank_roa: { simple: 'Lo que gana el banco sobre todo lo que maneja.', better: 'high', betterNote: 'En banca los números son pequeños: un 1 % ya es bueno.', example: '1 % = por cada 100 € que maneja (casi todo dinero de sus clientes), gana 1 €.' },
  net_interest_margin: { simple: 'Lo que gana prestando: intereses que cobra menos los que paga, sobre sus activos.', better: 'high', betterNote: 'Sube con los tipos de interés del BCE y baja cuando bajan.', example: '2 % = por cada 100 € de balance, gana 2 € al año solo con los intereses.' },
  cost_to_income: { simple: 'De cada euro que ingresa, cuánto se gasta en funcionar (sueldos, oficinas, tecnología).', better: 'low', example: '40 % = de cada euro ingresado, 40 céntimos son gastos. Por debajo del 45 % es muy eficiente; por encima del 60 %, caro.' },
  tangible_equity_ratio: { simple: 'El colchón del banco: cuánto podrían perder sus préstamos antes de comerse su capital.', better: 'high', betterNote: 'Es una aproximación: el dato oficial (CET1) no está en la fuente gratuita.', example: '6 % = podría perder 6 € de cada 100 € de activos y aún le quedaría capital.' },
  loans_to_assets: { simple: 'Qué parte de su balance está prestada a clientes.', better: 'depends', betterNote: 'Más préstamos = más negocio bancario clásico, pero también más riesgo de impagos.' },
  price_to_tangible_book: { simple: 'Cuánto pagas por cada euro de patrimonio real del banco.', better: 'low', betterNote: 'Un banco muy rentable (ROTE alto) merece cotizar por encima de 1.', example: '1,5× = pagas 1,5 € por cada euro de patrimonio tangible.' },
  shareholder_yield: { simple: 'Lo que el banco devuelve a sus dueños (dividendos más recompra de acciones) sobre lo que vale.', better: 'high', example: '8 % = con 1.000 € invertidos, el banco reparte 80 € al año entre dividendo y recompras.' },
  nii_growth: { simple: 'Cuánto ha crecido lo que gana prestando respecto al año anterior.', better: 'high' },
  market_cap: { simple: 'Lo que vale la empresa entera en bolsa.', better: 'depends', betterNote: 'Las grandes suelen ser más estables; las pequeñas, más arriesgadas.' },
  return_6m: { simple: 'Cuánto ha subido o bajado en los últimos 6 meses.', better: 'high' },
  return_12m: { simple: 'Cuánto ha subido o bajado en el último año.', better: 'high' },
  volatility_1y: { simple: 'Cuánto se ha movido su precio el último año.', better: 'low' },
  max_drawdown_5y: { simple: 'Lo máximo que ha llegado a caer en 5 años.', better: 'high', betterNote: 'Es negativo: cuanto más cerca de 0, mejor.' },
}
