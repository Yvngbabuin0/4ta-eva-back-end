/** Pesos chilenos con separador de miles: 1500 -> "$1.500". */
export function clp(valor) {
  return '$' + String(Math.round(valor)).replace(/\B(?=(\d{3})+(?!\d))/g, '.')
}
