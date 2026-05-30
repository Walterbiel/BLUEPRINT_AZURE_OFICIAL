-- ============================================================
-- Schema do Banco de Dados: db-vendas
-- Servidor: sql-server-dados-curso.database.windows.net
-- Módulo 02 — Armazenamento na Azure
-- Executar no DBeaver conectado ao banco db-vendas
-- ============================================================

-- ─── TABELAS PRINCIPAIS ──────────────────────────────────────

CREATE TABLE produtos (
    id_produto   INT IDENTITY(101,1) PRIMARY KEY,
    nome         NVARCHAR(200)  NOT NULL,
    categoria    NVARCHAR(100)  NOT NULL,
    subcategoria NVARCHAR(100),
    preco_base   DECIMAL(10,2)  NOT NULL,
    ativo        BIT            DEFAULT 1,
    dt_cadastro  DATE           DEFAULT GETDATE()
);

CREATE TABLE clientes (
    id_cliente  INT IDENTITY(1001,1) PRIMARY KEY,
    nome        NVARCHAR(200)  NOT NULL,
    email       NVARCHAR(200),
    cidade      NVARCHAR(100),
    estado      CHAR(2),
    regiao      NVARCHAR(50),
    segmento    NVARCHAR(50),
    dt_cadastro DATE           DEFAULT GETDATE()
);

CREATE TABLE vendas (
    id_venda      INT IDENTITY(1,1)  PRIMARY KEY,
    id_produto    INT                NOT NULL,
    id_cliente    INT                NOT NULL,
    dt_venda      DATETIME2          NOT NULL,
    quantidade    INT                NOT NULL CHECK (quantidade > 0),
    valor_unitario DECIMAL(10,2)     NOT NULL,
    valor_total   DECIMAL(10,2)      NOT NULL,
    canal         NVARCHAR(50),
    status        NVARCHAR(20)       DEFAULT 'concluida',
    regiao        NVARCHAR(50),
    CONSTRAINT fk_venda_produto FOREIGN KEY (id_produto) REFERENCES produtos(id_produto),
    CONSTRAINT fk_venda_cliente FOREIGN KEY (id_cliente) REFERENCES clientes(id_cliente)
);

-- ─── ÍNDICES PARA PERFORMANCE ────────────────────────────────

CREATE INDEX idx_vendas_dt_venda    ON vendas (dt_venda);
CREATE INDEX idx_vendas_id_produto  ON vendas (id_produto);
CREATE INDEX idx_vendas_id_cliente  ON vendas (id_cliente);
CREATE INDEX idx_vendas_regiao      ON vendas (regiao);
CREATE INDEX idx_clientes_regiao    ON clientes (regiao);
CREATE INDEX idx_produtos_categoria ON produtos (categoria);

-- ─── DADOS DE PRODUTOS ───────────────────────────────────────

INSERT INTO produtos (nome, categoria, subcategoria, preco_base, ativo, dt_cadastro) VALUES
    ('Notebook Dell Inspiron 15',        'Notebooks',    'Consumer',    3499.90, 1, '2023-01-10'),
    ('Notebook Lenovo IdeaPad 3',        'Notebooks',    'Consumer',    2999.90, 1, '2023-01-10'),
    ('Notebook Apple MacBook Air M2',    'Notebooks',    'Premium',     9499.90, 1, '2023-02-15'),
    ('Notebook HP Pavilion 15',          'Notebooks',    'Consumer',    2799.90, 1, '2023-01-10'),
    ('Mouse Logitech MX Master 3',       'Periféricos',  'Apontador',    499.90, 1, '2023-01-15'),
    ('Mouse Logitech M170 Wireless',     'Periféricos',  'Apontador',     89.90, 1, '2023-01-15'),
    ('Teclado Mecânico Redragon Kumara', 'Periféricos',  'Teclado',      349.90, 1, '2023-03-01'),
    ('Teclado Apple Magic Keyboard',     'Periféricos',  'Teclado',      899.90, 1, '2023-03-01'),
    ('Monitor Dell 27" 4K',              'Monitores',    'UHD',         2199.00, 1, '2023-01-20'),
    ('Monitor LG 24" Full HD',           'Monitores',    'Full HD',      999.00, 1, '2023-01-20'),
    ('Monitor Samsung 32" Curvo',        'Monitores',    'Full HD',     1499.00, 1, '2023-04-05'),
    ('Headset HyperX Cloud II',          'Headsets',     'Gaming',       499.90, 1, '2023-02-01'),
    ('Headset Sony WH-1000XM5',          'Headsets',     'Premium',     1699.90, 1, '2023-02-01'),
    ('Headset Jabra Evolve2 55',         'Headsets',     'Corporativo', 2199.90, 1, '2023-05-10'),
    ('Webcam Logitech C920',             'Periféricos',  'Câmera',       599.90, 1, '2023-02-20'),
    ('SSD Samsung 1TB NVMe',             'Armazenamento','NVMe',         599.90, 1, '2023-03-15'),
    ('SSD Kingston 500GB SATA',          'Armazenamento','SATA',         249.90, 1, '2023-03-15'),
    ('Memória RAM Kingston 16GB DDR4',   'Componentes',  'Memória',      299.90, 1, '2023-04-01'),
    ('Cabo USB-C 2m Anker',              'Acessórios',   'Cabo',          89.90, 1, '2023-01-05'),
    ('Hub USB-C 7 em 1 Anker',           'Acessórios',   'Hub',          299.90, 0, '2023-01-05');

-- ─── DADOS DE CLIENTES ───────────────────────────────────────

INSERT INTO clientes (nome, email, cidade, estado, regiao, segmento, dt_cadastro) VALUES
    ('João Silva',       'joao.silva@email.com',         'Porto Alegre',    'RS', 'Sul',          'Pessoa Física', '2023-06-15'),
    ('Maria Santos',     'maria.santos@techcorp.com.br', 'São Paulo',       'SP', 'Sudeste',      'Corporativo',   '2023-07-01'),
    ('Carlos Lima',      'carlos.lima@email.com',         'Manaus',         'AM', 'Norte',        'Pessoa Física', '2023-05-20'),
    ('Ana Oliveira',     'ana.oliveira@startup.io',       'Recife',         'PE', 'Nordeste',     'Corporativo',   '2023-08-10'),
    ('Pedro Ferreira',   'pedro.f@email.com',             'Curitiba',       'PR', 'Sul',          'Pessoa Física', '2023-04-25'),
    ('Juliana Costa',    'juliana@empresa.com.br',        'Belo Horizonte', 'MG', 'Sudeste',      'Corporativo',   '2023-09-05'),
    ('Rafael Almeida',   'rafael.almeida@email.com',      'Fortaleza',      'CE', 'Nordeste',     'Pessoa Física', '2023-03-18'),
    ('Fernanda Rocha',   'fernanda@techfirm.com',         'Brasília',       'DF', 'Centro-Oeste', 'Corporativo',   '2023-10-02'),
    ('Lucas Martins',    'lucas.m@email.com',             'Florianópolis',  'SC', 'Sul',          'Pessoa Física', '2023-07-22'),
    ('Patrícia Souza',   'patricia.s@empresa.net',        'Campinas',       'SP', 'Sudeste',      'Corporativo',   '2023-11-15');

-- ─── DADOS DE VENDAS (AMOSTRA) ───────────────────────────────

INSERT INTO vendas (id_produto, id_cliente, dt_venda, quantidade, valor_unitario, valor_total, canal, status, regiao) VALUES
    (101, 1002, '2024-01-02 09:15:00', 1, 3499.90, 3499.90,  'site',        'concluida', 'Sudeste'),
    (106, 1001, '2024-01-02 10:30:00', 2,   89.90,  179.80,  'marketplace', 'concluida', 'Sul'),
    (109, 1010, '2024-01-02 14:00:00', 1, 2199.00, 2199.00,  'site',        'concluida', 'Sudeste'),
    (112, 1005, '2024-01-03 08:45:00', 1,  499.90,  499.90,  'app-mobile',  'concluida', 'Sul'),
    (103, 1008, '2024-01-03 11:20:00', 1, 9499.90, 9499.90,  'site',        'concluida', 'Centro-Oeste'),
    (107, 1009, '2024-01-03 15:00:00', 1,  349.90,  349.90,  'marketplace', 'concluida', 'Sul'),
    (116, 1002, '2024-01-04 09:00:00', 2,  599.90, 1199.80,  'site',        'concluida', 'Sudeste'),
    (110, 1002, '2024-01-04 13:30:00', 1,  999.00,  999.00,  'loja-fisica', 'concluida', 'Sudeste'),
    (105, 1010, '2024-01-05 10:15:00', 3,  499.90, 1499.70,  'site',        'concluida', 'Sudeste'),
    (102, 1006, '2024-01-05 14:45:00', 1, 2999.90, 2999.90,  'app-mobile',  'concluida', 'Sudeste');

-- ─── CONSULTAS DE VALIDAÇÃO ──────────────────────────────────

SELECT 'produtos' AS tabela, COUNT(*) AS total_registros FROM produtos
UNION ALL
SELECT 'clientes', COUNT(*) FROM clientes
UNION ALL
SELECT 'vendas', COUNT(*) FROM vendas;

-- Ticket médio por canal
SELECT
    canal,
    COUNT(id_venda)       AS qtd_vendas,
    SUM(valor_total)      AS faturamento_total,
    AVG(valor_total)      AS ticket_medio
FROM vendas
WHERE status = 'concluida'
GROUP BY canal
ORDER BY faturamento_total DESC;

-- Top categorias de produto
SELECT
    p.categoria,
    COUNT(v.id_venda)  AS qtd_vendas,
    SUM(v.valor_total) AS total_vendido
FROM vendas v
JOIN produtos p ON v.id_produto = p.id_produto
WHERE v.status = 'concluida'
GROUP BY p.categoria
ORDER BY total_vendido DESC;
