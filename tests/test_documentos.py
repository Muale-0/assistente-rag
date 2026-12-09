import pytest

from rag.documentos import (TAMANHO_JANELA, DocumentoInvalido, carregar_bytes, carregar_pasta,
                            trechos_de_markdown, trechos_de_texto)

MARKDOWN = """# Manual

> Documento fictício, criado apenas para demonstração.

## Férias

Texto sobre férias.

> O prazo é de 10 dias.

## Benefícios

Texto sobre benefícios.
"""


def test_markdown_vira_um_trecho_por_secao():
    trechos = trechos_de_markdown(MARKDOWN, "manual.md")
    assert [t.id for t in trechos] == ["manual.md#Férias", "manual.md#Benefícios"]
    assert trechos[0].secao == "Manual › Férias"


def test_remove_so_o_aviso_de_demonstracao_e_mantem_outras_citacoes():
    texto = " ".join(t.texto for t in trechos_de_markdown(MARKDOWN, "manual.md"))
    assert "Documento fictício" not in texto
    assert "O prazo é de 10 dias." in texto


def test_markdown_so_com_titulo_principal_usa_o_nivel_1_como_secao():
    trechos = trechos_de_markdown("# A\n\nTexto A.\n\n# B\n\nTexto B.", "x.md")
    assert [t.secao for t in trechos] == ["A", "B"]


def test_secao_longa_e_subdividida():
    corpo = "\n\n".join(f"Parágrafo {i} com bastante texto. " * 8 for i in range(10))
    trechos = trechos_de_markdown(f"## Longa\n\n{corpo}", "longo.md")
    assert len(trechos) > 1
    assert all(len(t.texto) <= TAMANHO_JANELA for t in trechos)
    assert trechos[0].secao == "Longa (parte 1)"


def test_secoes_repetidas_tem_ids_unicos():
    trechos = trechos_de_markdown("## Exemplo\n\nUm.\n\n## Exemplo\n\nDois.", "d.md")
    assert len({t.id for t in trechos}) == 2


def test_texto_longo_vira_janelas_com_sobreposicao():
    paragrafos = [f"Parágrafo {i} " + "x" * 400 for i in range(6)]
    trechos = trechos_de_texto("\n\n".join(paragrafos), "longo.txt")
    assert len(trechos) > 1
    # o último parágrafo de uma janela é repetido no começo da próxima
    assert trechos[0].texto.split("\n\n")[-1] == trechos[1].texto.split("\n\n")[0]


def test_texto_sem_linhas_em_branco_respeita_a_janela():
    texto = "\n".join(f"Linha {i} de um arquivo sem parágrafos." for i in range(200))
    trechos = carregar_bytes("linhas.txt", texto.encode())
    assert len(trechos) > 5
    assert all(len(t.texto) <= TAMANHO_JANELA for t in trechos)


def test_ignora_bom_do_utf8():
    trechos = carregar_bytes("bom.md", "﻿# Título\n\n## Seção\n\nTexto.".encode())
    assert trechos[0].secao == "Título › Seção"


def test_formato_nao_suportado():
    with pytest.raises(DocumentoInvalido, match="formato não suportado"):
        carregar_bytes("planilha.xlsx", b"123")


def test_arquivo_vazio():
    with pytest.raises(DocumentoInvalido, match="vazio"):
        carregar_bytes("vazio.txt", b"   ")


def test_pdf_corrompido():
    with pytest.raises(DocumentoInvalido, match="PDF"):
        carregar_bytes("quebrado.pdf", b"isto nao e um pdf")


def test_pasta_com_arquivo_invalido_carrega_os_outros(tmp_path):
    (tmp_path / "bom.md").write_text("## Seção\n\nConteúdo válido.", encoding="utf-8")
    (tmp_path / "vazio.md").write_text("   ", encoding="utf-8")
    erros: list[str] = []
    trechos = carregar_pasta(tmp_path, erros)
    assert len(trechos) == 1 and len(erros) == 1 and "vazio.md" in erros[0]


def test_pasta_inexistente():
    with pytest.raises(DocumentoInvalido, match="não existe"):
        carregar_pasta("pasta_que_nao_existe")
