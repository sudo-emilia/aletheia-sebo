-- Acervo inicial de demonstração.

SET NAMES utf8mb4;

INSERT INTO produtos
    (titulo, autor, tipo, genero, preco, estado, descricao, historia, selos, fotos, exemplar_unico, estoque, criado_em)
VALUES
('Dom Casmurro', 'Machado de Assis', 'livro_usado', 'Romance', 32.00, 'bom',
 'Edição de bolso com capa ilustrada. Lombada firme e miolo completo.',
 'Na folha de rosto, uma dedicatória a lápis: "Para a Helena, que também duvida de tudo." Algumas passagens sublinhadas no capítulo do ciúme.',
 '["com_dedicatoria", "marcas_leitura", "paginas_amareladas"]', '[]', TRUE, 1, NOW() - INTERVAL 1 DAY),

('Grande Sertão: Veredas', 'João Guimarães Rosa', 'livro_usado', 'Romance', 68.00, 'muito_bom',
 'Capa dura com sobrecapa preservada. Mapa ilustrado nas guardas.',
 'Veio de uma biblioteca de família de Minas Gerais. Ex-líbris carimbado na primeira página.',
 '["capa_original", "paginas_amareladas"]', '[]', TRUE, 1, NOW() - INTERVAL 2 DAY),

('A Hora da Estrela', 'Clarice Lispector', 'livro_usado', 'Romance', 24.90, 'bom',
 'Edição antiga, papel levemente amarelado, sem rasgos.',
 NULL,
 '["paginas_amareladas", "com_anotacoes"]', '[]', TRUE, 1, NOW() - INTERVAL 3 DAY),

('O Cortiço', 'Aluísio Azevedo', 'livro_novo', 'Romance', 39.90, 'novo',
 'Edição comentada, com introdução e notas de leitura.',
 NULL,
 '[]', '[]', FALSE, 8, NOW() - INTERVAL 10 DAY),

('Vidas Secas', 'Graciliano Ramos', 'livro_novo', 'Romance', 44.90, 'novo',
 'Edição recente em capa flexível.',
 NULL,
 '[]', '[]', FALSE, 5, NOW() - INTERVAL 12 DAY),

('Antologia Poética', 'Carlos Drummond de Andrade', 'livro_usado', 'Poesia', 55.00, 'muito_bom',
 'Seleção organizada pelo próprio poeta. Capa original.',
 'Primeira edição desta coletânea, guardada por décadas entre discos e cartas.',
 '["primeira_edicao", "capa_original"]', '[]', TRUE, 1, NOW() - INTERVAL 4 HOUR),

('Quintais de Concreto', 'Lia Moraes', 'independente', 'Poesia', 35.00, 'novo',
 'Poemas sobre a cidade, os muros e quem passa por eles. Publicação independente com tiragem numerada.',
 NULL,
 '[]', '[]', FALSE, 12, NOW() - INTERVAL 5 DAY),

('Cartografia do Esquecimento', 'Rafael Dutra', 'independente', 'Ficção', 42.00, 'novo',
 'Contos curtos ambientados em sebos, rodoviárias e bibliotecas de bairro.',
 NULL,
 '[]', '[]', FALSE, 7, NOW() - INTERVAL 6 DAY),

('Clube da Esquina', 'Milton Nascimento e Lô Borges', 'vinil', 'MPB', 280.00, 'muito_bom',
 'LP duplo, capa dupla original. Discos com poucos sinais de uso.',
 'Comprado em 1972 numa loja de discos de Belo Horizonte. Encarte ainda com o preço da época colado.',
 '["capa_original", "encarte", "edicao_nacional"]', '[]', TRUE, 1, NOW() - INTERVAL 2 HOUR),

('Tropicália ou Panis et Circencis', 'Vários artistas', 'vinil', 'MPB', 190.00, 'bom',
 'Reedição em vinil com capa sanfonada.',
 NULL,
 '["riscos_leves", "edicao_nacional"]', '[]', TRUE, 1, NOW() - INTERVAL 7 DAY),

('Kind of Blue', 'Miles Davis', 'vinil', 'Jazz', 160.00, 'muito_bom',
 'Prensagem importada, vinil 180 g.',
 NULL,
 '["edicao_importada", "encarte"]', '[]', TRUE, 1, NOW() - INTERVAL 8 DAY),

('Da Lama ao Caos', 'Chico Science & Nação Zumbi', 'cd', 'Manguebeat', 45.00, 'muito_bom',
 'CD com encarte completo e caixa sem trincas.',
 NULL,
 '["encarte", "capa_original"]', '[]', TRUE, 1, NOW() - INTERVAL 9 DAY),

('Acabou Chorare', 'Novos Baianos', 'cd', 'MPB', 29.90, 'novo',
 'CD remasterizado, lacrado.',
 NULL,
 '[]', '[]', FALSE, 6, NOW() - INTERVAL 15 DAY),

('Central do Brasil', 'Walter Salles', 'dvd', 'Drama', 25.00, 'bom',
 'DVD com extras e encarte. Disco sem riscos aparentes.',
 NULL,
 '["encarte", "edicao_nacional"]', '[]', TRUE, 1, NOW() - INTERVAL 11 DAY),

('Cidade de Deus', 'Fernando Meirelles', 'dvd', 'Drama', 22.00, 'regular',
 'Caixa com marcas de uso; disco funcionando normalmente.',
 NULL,
 '["riscos_leves"]', '[]', TRUE, 1, NOW() - INTERVAL 14 DAY),

('Memórias Póstumas de Brás Cubas', 'Machado de Assis', 'livro_usado', 'Romance', 28.00, 'regular',
 'Exemplar vendido recentemente.',
 NULL,
 '["marcas_leitura"]', '[]', TRUE, 0, NOW() - INTERVAL 20 DAY);

-- ISBN de algumas edições: a capa da edição é carregada do Open Library pelo ISBN
UPDATE produtos SET isbn = '9788582850350' WHERE titulo = 'Dom Casmurro';
UPDATE produtos SET isbn = '9788501114778' WHERE titulo = 'Vidas Secas';
UPDATE produtos SET isbn = '9788543801636' WHERE titulo = 'Memórias Póstumas de Brás Cubas';
UPDATE produtos SET isbn = '9786559210572' WHERE titulo = 'Grande Sertão: Veredas';
UPDATE produtos SET isbn = '9786555320350' WHERE titulo = 'A Hora da Estrela';
UPDATE produtos SET isbn = '9788593828966' WHERE titulo = 'O Cortiço';
UPDATE produtos SET isbn = '9786555874624' WHERE titulo = 'Antologia Poética';
