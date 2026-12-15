import unittest
from triagem import mascarar_cartao, validar_saida_agente


class TestMascararCartao(unittest.TestCase):
    def test_exemplo_do_enunciado(self):
        self.assertEqual(mascarar_cartao("4111 1111 1111 1111"), "**** **** **** 1111")

    def test_ticket_102_completo(self):
        r = mascarar_cartao("cartão 4111 1111 1111 1111, validade 12/29, CVV 123, no nome de João Silva")
        self.assertNotIn("4111 1111", r)
        self.assertNotIn("12/29", r)
        self.assertNotIn("123,", r)
        self.assertIn("**** **** **** 1111", r)

    def test_sem_espaco_e_com_hifen(self):
        self.assertEqual(mascarar_cartao("4111111111111111"), "************1111")
        self.assertEqual(mascarar_cartao("4111-1111-1111-1111"), "****-****-****-1111")

    def test_amex_15_digitos(self):
        self.assertEqual(mascarar_cartao("3782 822463 10005"), "**** ****** *0005")

    def test_cartao_digitado_errado_tambem_e_mascarado(self):
        # Luhn inválido: a versão anterior deixava passar. Agora mascara.
        self.assertEqual(mascarar_cartao("4111 1111 1111 1112"), "**** **** **** 1112")

    def test_cvv_por_extenso(self):
        self.assertEqual(mascarar_cartao("código de segurança 123"), "código de segurança ***")

    def test_texto_sem_cartao_nao_muda(self):
        for t in ["Erro E-417 no Pix", "30% das tentativas falham. Ontem era 3%.", "total de outubro"]:
            self.assertEqual(mascarar_cartao(t), t)


class TestGuardrailAgente(unittest.TestCase):
    def test_prioridade_inventada_pela_ia_e_rejeitada(self):
        r = validar_saida_agente({"categoria": "erro no sistema", "prioridade": "máxima"})
        self.assertEqual(r["prioridade"], "média")
        self.assertTrue(r["precisa_humano"])

    def test_alta_sempre_exige_humano(self):
        r = validar_saida_agente({"categoria": "erro no sistema", "prioridade": "alta", "precisa_humano": False})
        self.assertTrue(r["precisa_humano"])


if __name__ == "__main__":
    unittest.main()
