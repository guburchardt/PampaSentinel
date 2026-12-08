import { describe, expect, test } from 'vitest'

import mensagens from '../../../infra/keycloak/themes/pampasentinel/login/messages/messages_pt_BR.properties?raw'
import realm from '../../../infra/keycloak/pampasentinel-realm.json?raw'

/** Valor de uma chave do .properties, com os escapes \uXXXX resolvidos. */
const valor = (chave: string) =>
  new RegExp(`^${chave}=(.*)$`, 'm')
    .exec(mensagens)?.[1]
    ?.replace(/\\u([0-9a-f]{4})/gi, (_, h: string) => String.fromCharCode(parseInt(h, 16)))

describe('mensagem de login recusado (REV-R1-C-3)', () => {
  test('avisa do bloqueio temporário com o limite do realm, sem dizer se a conta está bloqueada', () => {
    const { failureFactor } = JSON.parse(realm) as { failureFactor: number }
    const mensagem = valor('invalidUserMessage')

    expect(mensagem, 'o tema não sobrescreve invalidUserMessage').toBeDefined()
    expect(mensagem).toMatch(/bloquead/i)
    expect(mensagem).toContain(String(failureFactor))
  })
})

// O Keycloak usa chave própria para a conta travada: um texto diferente revelaria o bloqueio.
test.each(['accountTemporarilyDisabledMessage', 'accountPermanentlyDisabledMessage'])(
  '%s repete a mensagem de login recusado',
  (chave) => {
    expect(valor(chave)).toBe(valor('invalidUserMessage'))
  },
)
