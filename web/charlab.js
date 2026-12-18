// CharLab: campos dos nós e registro da aba lateral (i); o texto e o desenho do painel ficam em guide.js.
import { app } from "../../scripts/app.js";
import { OPTIONS_EN, SWITCHES_EN, SLOTS_EN } from "./options_en.js";
import { render } from "./guide.js";

function usarFicha(item) {
  // aplica a ficha salva no CharLab Personagem selecionado (ou no primeiro do workflow) e a seed no CharLab Gerar
  const nos = app.graph?._nodes || [];
  const sel = Object.values(app.canvas?.selected_nodes || {});
  const no = sel.find((n) => EH_PERSONAGEM(n.comfyClass)) || nos.find((n) => EH_PERSONAGEM(n.comfyClass));
  const en = idioma() === "en";
  if (!no) return en ? "Open a workflow with the all-in-one character node first (More workflows)."
    : "Abra um workflow com o nó Personagem (tudo em um), em Outros workflows.";
  let ignorados = 0;
  for (const [nome, valor] of Object.entries(item.ficha || {})) {
    const w = no.widgets?.find((x) => x.name === nome);
    const opcoes = w?.options?.values;
    if (!w || (Array.isArray(opcoes) && !opcoes.includes(valor))) { ignorados++; continue; }
    w.value = valor;
  }
  const gerar = nos.find((n) => n.comfyClass === "CharLabGerar");
  const seed = gerar?.widgets?.find((x) => x.name === "seed");
  if (seed && item.seed != null) {
    seed.value = item.seed;
    const ctrl = gerar.widgets.find((x) => x.name === "control_after_generate");
    if (ctrl) ctrl.value = "fixed";
    const lote = gerar.widgets.find((x) => x.name === "variacoes");
    if (lote && item.variacoes) lote.value = item.variacoes; // mesma seed + mesmo lote = mesma imagem
  }
  // o ComfyUI reescreve o estado dos campos depois de mudar os valores por código (num quadro seguinte)
  setTimeout(() => atualizar(no), 0);
  setTimeout(() => atualizar(no), 200);
  app.graph.setDirtyCanvas(true, true);
  const comSeed = seed ? `, seed ${item.seed}` : "";
  if (en) return `Applied to character node #${no.id}${comSeed}` +
    (ignorados ? ` · ${ignorados} field(s) no longer exist and were left as they were.` : ".");
  return `Ficha aplicada no nó de personagem #${no.id}${comSeed}` +
    (ignorados ? ` · ${ignorados} campo(s) não existem mais e ficaram como estavam.` : ".");
}

// o switch EN/PT grava a configuração e rotula de novo os nós já abertos
function definirIdioma(portugues) {
  const em = app.extensionManager?.setting;
  if (em?.set) em.set("CharLab.Portugues", portugues);
  else app.ui?.settings?.setSettingValue?.("CharLab.Portugues", portugues);
  for (const no of app.graph?._nodes || []) if (EH_NOSSO(no.comfyClass)) rotular(no);
  app.graph?.setDirtyCanvas?.(true, true);
}

// idioma: switch EN/PT no painel (configuração CharLab.Portugues); inglês é o padrão
function idioma() {
  const c = app.extensionManager?.setting?.get?.bind(app.extensionManager.setting) ?? app.ui?.settings?.getSettingValue?.bind(app.ui.settings);
  try {
    return c?.("CharLab.Portugues") ? "pt-BR" : "en";
  } catch (e) { return "en"; } // sem configurações: inglês
}

const AVANCADOS = ["largura", "altura", "ocupar", "grade", "cores_max"];
const NIVEIS_INTIMA = [1, 2]; // roupa íntima e roupa de banho: o campo roupa_intima aparece
// caixa de cada seção → campos que ela mostra/esconde (igual ao SECOES_PERSONAGEM do nodes.py)
// (nos nós da cadeia não há essas caixas: a seção vale como aberta)
const SECOES_CAMPOS = {
  corpo: ["corpo_pernas", "corpo_coxas", "corpo_bunda", "corpo_seios", "corpo_gordura", "corpo_musculos"],
  ver_roupa: ["roupa", "nivel_roupa", "intima_tipo", "roupa_intima"],
  ver_pose: ["pose_corpo", "objeto", "acao", "parceiro", "pose", "gesto_maos", "expressao"],
  ver_cena: ["enquadramento", "angulo", "foco", "foco_outro", "cenario", "grupo", "companheiro_1", "companheiro_2", "outros"],
  ver_estilo: ["estilo", "paleta", "resolucao", "fundo", "contorno", "detalhes", "negativo"],
  ver_modelos: ["modelo", "lora", "forca_lora", "lora_extra", "forca_lora_extra"],
  avancado: AVANCADOS,
};
const VIGIADOS = [...Object.keys(SECOES_CAMPOS), "tipo", "foco", "nivel_roupa", "intima_tipo", "pose_corpo", "grupo", "acao"];

// ações a dois (abrem parceiro), lidas do servidor (presets.json)
const ACOES_PARCEIRO = new Set();
fetch("/charlab/status").then((r) => r.json()).then((d) => {
  (d.acoes_parceiro || []).forEach((a) => ACOES_PARCEIRO.add(a));
}).catch(() => {});

function mostrar(no, nome, visivel) {
  const w = no.widgets?.find((x) => x.name === nome);
  if (!w) return;
  if (w._charlabTipo === undefined) {
    w._charlabTipo = w.type;
    w._charlabTamanho = w.computeSize;
  }
  w.hidden = !visivel;
  w.type = visivel ? w._charlabTipo : "hidden";
  w.computeSize = visivel ? w._charlabTamanho : () => [0, -4];
}

function atualizar(no, novo = {}) {
  // `novo`: o valor que acabou de mudar (nesta versão do ComfyUI, ler o campo no callback ainda devolve o antigo)
  const valor = (n) => (n in novo ? novo[n] : no.widgets?.find((x) => x.name === n)?.value);
  const ehSprite = () => String(valor("tipo") || "sprite").startsWith("sprite");
  // condição própria de cada campo (dentro da seção aberta)
  const cond = {
    // só valem no sprite: o menu estilo (PC-98...), paleta, contorno, detalhes e a LoRA de pixel art (anime e realista os ignoram)
    estilo: ehSprite(),
    paleta: ehSprite(), contorno: ehSprite(), detalhes: ehSprite(), lora: ehSprite(), forca_lora: ehSprite(),
    foco_outro: String(valor("foco") || "").startsWith("outro"),
    objeto: String(valor("pose_corpo") || "").includes("objeto"),
    parceiro: ACOES_PARCEIRO.has(String(valor("acao") || "")),
    outros: !String(valor("grupo") || "1").startsWith("1"),
    // o controle deslizante avisa valores quebrados (1.19…) antes de arredondar para o passo
    intima_tipo: NIVEIS_INTIMA.includes(Math.round(Number(valor("nivel_roupa")))),
    roupa_intima: NIVEIS_INTIMA.includes(Math.round(Number(valor("nivel_roupa"))))
      && String(valor("intima_tipo") || "").startsWith("custom"),
  };
  for (const [caixa, campos] of Object.entries(SECOES_CAMPOS)) {
    const aberta = no.widgets?.some((x) => x.name === caixa) ? !!valor(caixa) : true;
    for (const n of campos) mostrar(no, n, aberta && (n in cond ? cond[n] : true));
  }
  const tam = no.computeSize();
  no.setSize([Math.max(no.size[0], tam[0]), tam[1]]);
  no.setDirtyCanvas?.(true, true);
}

function ligar(no) {
  for (const n of VIGIADOS) {
    const w = no.widgets?.find((x) => x.name === n);
    if (!w || w._charlabLigado) continue;
    const antes = w.callback;
    w.callback = function (valorNovo, ...resto) {
      const r = antes?.apply(this, [valorNovo, ...resto]);
      // o ComfyUI reescreve o estado dos campos logo depois do callback e só atualiza o valor lido mais tarde:
      // atualiza no tick seguinte, com o valor novo que o callback recebeu
      setTimeout(() => atualizar(no, { [n]: valorNovo }), 0);
      return r;
    };
    w._charlabLigado = true;
  }
  atualizar(no);
}

// Workflows salvos com versões antigas do CharLab Personagem guardam os valores por posição; com campos novos, cada
// valor cairia no campo errado (ex.: o nome do modelo num menu de LoRA, e o ComfyUI acusa "modelo ausente").
// Aqui os valores são reposicionados pelo nome. A partir desta versão, os nomes vão junto em properties.charlab_campos.
const LEGADO_17 = ["nome", "aparencia", "roupa", "pose", "negativo", "enquadramento", "estilo", "paleta", "largura",
  "altura", "ocupar", "grade", "cores_max", "contorno", "modelo", "lora", "forca_lora"];
const LEGADO_18 = ["nome", "aparencia", "roupa", "nivel_roupa", "pose", "negativo", "enquadramento", "estilo", "paleta",
  "largura", "altura", "ocupar", "grade", "cores_max", "contorno", "modelo", "lora", "forca_lora"];
const LEGADO_21 = [...LEGADO_18, "lora_extra", "forca_lora_extra", "detalhes"];
const LEGADO_28 = ["nome", "biblioteca", "aparencia", "roupa", "nivel_roupa", "pose", "expressao", "enquadramento",
  "foco", "foco_outro", "maos", "gesto_maos", "negativo", "estilo", "paleta", "contorno", "detalhes", "modelo", "lora",
  "forca_lora", "lora_extra", "forca_lora_extra", "avancado", "largura", "altura", "ocupar", "grade", "cores_max"];
const LEGADO_29 = [...LEGADO_28, "fundo"];
const LEGADO_31 = ["nome", "biblioteca", "aparencia", "roupa", "nivel_roupa", "roupa_intima", "pose", "expressao",
  "enquadramento", "foco", "foco_outro", "maos", "gesto_maos", "negativo", "estilo", "paleta", "resolucao", "fundo",
  "contorno", "detalhes", "modelo", "lora", "forca_lora", "lora_extra", "forca_lora_extra", "avancado", "largura",
  "altura", "ocupar", "grade", "cores_max"];
const LEGADO_33 = [...LEGADO_31.slice(0, 7), "pose_corpo", "objeto", ...LEGADO_31.slice(7)];
const LEGADO_36 = [...LEGADO_33.slice(0, 9), "grupo", "outros", ...LEGADO_33.slice(9, 12), "angulo", ...LEGADO_33.slice(12)];
const LEGADOS = { 17: LEGADO_17, 18: LEGADO_18, 21: LEGADO_21, 28: LEGADO_28, 29: LEGADO_29, 31: LEGADO_31, 33: LEGADO_33,
  36: LEGADO_36 };
const RENOMEADOS = { "branco (recomendado)": "branco", "verde chroma (roupa ou cabelo claros)": "verde chroma" };
const TECNICOS = new Set(["largura", "altura", "ocupar", "grade", "cores_max"]); // voltam ao automático

const EH_PERSONAGEM = (c) => c === "CharLabPersonagem";
const EH_CADEIA = (c) => /^CharLab(Corpo|Roupa|Pose|Camera|Estilo)$/.test(c || ""); // nós encadeáveis (v12)
const EH_FICHA = (c) => EH_PERSONAGEM(c) || EH_CADEIA(c);
let PADROES = {}; // padrão de cada campo do CharLab Personagem, lido da definição do nó

function aplicarPorNome(no, porNome) {
  for (const w of no.widgets) {
    if (!(w.name in porNome)) continue;
    const opcoes = w.options?.values;
    const v = RENOMEADOS[porNome[w.name]] ?? porNome[w.name];
    if (!Array.isArray(opcoes) || opcoes.includes(v)) w.value = v;
  }
}

function migrar(no, info) {
  // v11: os valores vão salvos pelo nome (properties.charlab_valores). Carregar pela posição deslocou os campos
  // em 30/11/2026 (negativo com o nome da paleta, força da LoRA em 0); pelo nome isso não acontece.
  const salvos = info?.properties?.charlab_valores;
  if (salvos && typeof salvos === "object" && no.widgets) {
    aplicarPorNome(no, salvos);
    return;
  }
  const valores = info?.widgets_values;
  if (!Array.isArray(valores) || !no.widgets) return;
  const atuais = no.widgets.map((w) => w.name);
  const antigos = info.properties?.charlab_campos || LEGADOS[valores.length];
  if (!antigos || antigos.length !== valores.length) return;
  if (antigos.join() === atuais.join()) return;
  const porNome = Object.fromEntries(antigos.map((n, i) => [n, RENOMEADOS[valores[i]] ?? valores[i]]));
  if (porNome.maos === false) porNome.gesto_maos = "nenhum"; // v11: a caixa 'maos' virou a opção 'nenhum' do gesto
  // v12: o texto da roupa íntima agora só aparece com 'custom' no menu novo
  if (porNome.roupa_intima && !porNome.intima_tipo) porNome.intima_tipo = "custom (escrever)";
  for (const w of no.widgets) {
    const opcoes = w.options?.values;
    // até a v3 o fundo só valia com 'avançado' ligado: desligado, ele vira o automático de agora
    const fundoIgnorado = w.name === "fundo" && !antigos.includes("resolucao") && !porNome.avancado;
    if (w.name in porNome && !TECNICOS.has(w.name) && !fundoIgnorado &&
        (!Array.isArray(opcoes) || opcoes.includes(porNome[w.name]))) {
      w.value = porNome[w.name];
    } else if (w.name in PADROES) {
      w.value = PADROES[w.name]; // campo novo (ou valor que não existe mais): o padrão do nó
    }
  }
  console.info(`[CharLab] CharLab Personagem #${no.id}: campos de uma versão antiga reposicionados pelo nome.`);
}

app.registerExtension({
  name: "CharLab.Migracao",
  async beforeRegisterNodeDef(tipo, dados) {
    if (!EH_FICHA(dados.name)) return;
    const legado = EH_PERSONAGEM(dados.name);
    for (const grupo of ["required", "optional"]) {
      for (const [nome, spec] of Object.entries(dados.input?.[grupo] || {})) {
        const [tipoCampo, cfg] = spec;
        if (cfg && "default" in cfg) PADROES[nome] = cfg.default;
        else if (Array.isArray(tipoCampo)) PADROES[nome] = tipoCampo[0];
        else if (tipoCampo === "BOOLEAN") PADROES[nome] = false;
        else if (tipoCampo === "STRING") PADROES[nome] = "";
      }
    }
    const configurar = tipo.prototype.onConfigure;
    tipo.prototype.onConfigure = function (info) {
      const r = configurar?.apply(this, arguments);
      if (legado) migrar(this, info);
      setTimeout(() => ligar(this), 0);
      return r;
    };
    // no clique, o ComfyUI avisa pelo onWidgetChanged (nem sempre chama o callback do campo)
    const mudou = tipo.prototype.onWidgetChanged;
    tipo.prototype.onWidgetChanged = function (nome, valor, ...resto) {
      const r = mudou?.apply(this, [nome, valor, ...resto]);
      if (VIGIADOS.includes(nome)) setTimeout(() => atualizar(this, { [nome]: valor }), 0);
      return r;
    };
    const serializar = tipo.prototype.onSerialize;
    tipo.prototype.onSerialize = function (o) {
      const r = serializar?.apply(this, arguments);
      const ws = this.widgets || [];
      o.properties = { ...(o.properties || {}), charlab_campos: ws.map((w) => w.name),
        charlab_valores: Object.fromEntries(ws.map((w) => [w.name, w.value])) };
      return r;
    };
  },
});

// v11: rótulos em português comum. Só o texto mostrado muda: o nome interno (e os workflows salvos) continua o mesmo.
const ROTULOS_PT = {
  tipo: "tipo de imagem", nome: "nome", biblioteca: "personagem guardado", aparencia: "aparência (em inglês)",
  corpo_pernas: "pernas", corpo_coxas: "coxas", corpo_bunda: "bunda", corpo_seios: "seios", corpo_gordura: "gordura",
  corpo_musculos: "músculos", roupa: "roupa (em inglês)",
  nivel_roupa: "quantidade de roupa", intima_tipo: "roupa de baixo", roupa_intima: "roupa de baixo (escrever, em inglês)", pose_corpo: "pose",
  objeto: "objeto na mão (em inglês)", acao: "ação", parceiro: "parceiro (em inglês)",
  pose: "detalhe da pose (em inglês)", gesto_maos: "mãos", expressao: "expressão", enquadramento: "tipo de foto",
  angulo: "ângulo da câmera", foco: "destaque", foco_outro: "destaque (em inglês)", cenario: "cenário",
  grupo: "quantas pessoas", companheiro_1: "acompanhante 1 (já criado)", companheiro_2: "acompanhante 2 (já criado)",
  outros: "outras pessoas (em inglês, 1 por linha)", estilo: "estilo do pixel", paleta: "cores (paleta)",
  resolucao: "tamanho do sprite", fundo: "cor do fundo", contorno: "contorno escuro",
  detalhes: "guardar detalhes pequenos", negativo: "evitar (em inglês)", modelo: "modelo de desenho",
  lora: "estilo extra (LoRA)", forca_lora: "força do estilo extra", lora_extra: "2º estilo extra (LoRA)",
  forca_lora_extra: "força do 2º estilo", largura: "largura (px)", altura: "altura (px)", ocupar: "margem do busto",
  grade: "tamanho do bloco (px)", cores_max: "máximo de cores", seed: "número da variação",
  variacoes: "quantas opções", extra_positivo: "pedir também (em inglês)", extra_negativo: "evitar também (em inglês)",
  descricao: "descrição (em português)", novo: "o que desenhar (em inglês)", evitar: "evitar (em inglês)",
  forca: "força", crescer: "pode crescer (px)", modelo_fundo: "removedor de fundo", recorte_por_cor: "recortar pela cor",
  ampliar_previa: "zoom da prévia", ampliado: "salvar ampliado (×)", recortar: "cortar a sobra",
  atualizar_ficha: "atualizar a ficha", lado: "tamanho das imagens (px)", modo: "modo", area_arquivo: "área (arquivo)",
};
const ROTULOS_EN = {
  tipo: "image type", nome: "name", biblioteca: "saved character", aparencia: "appearance (in English)",
  corpo: "adjust body", corpo_pernas: "legs", corpo_coxas: "thighs", corpo_bunda: "butt", corpo_seios: "breasts",
  corpo_gordura: "fat", corpo_musculos: "muscles", roupa: "outfit (in English)",
  nivel_roupa: "amount of clothing", intima_tipo: "underwear", roupa_intima: "underwear (write, in English)",
  pose_corpo: "pose", objeto: "held object (in English)", acao: "action",
  parceiro: "partner (in English)", pose: "pose detail (in English)", gesto_maos: "hands",
  expressao: "expression", enquadramento: "shot type", angulo: "camera angle", foco: "highlight",
  foco_outro: "highlight (in English)", cenario: "scene", grupo: "how many people",
  companheiro_1: "companion 1 (already created)", companheiro_2: "companion 2 (already created)",
  outros: "other people (in English, 1 per line)", estilo: "pixel style", paleta: "colors (palette)",
  resolucao: "sprite size", fundo: "background color", contorno: "dark outline", detalhes: "keep small details",
  negativo: "avoid (in English)", modelo: "drawing model", lora: "extra style (LoRA)",
  forca_lora: "extra style strength", lora_extra: "2nd extra style (LoRA)", forca_lora_extra: "2nd style strength",
  avancado: "advanced (manual)", largura: "width (px)", altura: "height (px)", ocupar: "bust margin",
  grade: "block size (px)", cores_max: "max colors", seed: "variation number", variacoes: "how many options",
  extra_positivo: "also ask for (in English)", extra_negativo: "also avoid (in English)", lente: "lens",
  camera: "camera", filtro: "filter", tom: "color tone", descricao: "description (in your language)",
  novo: "what to draw (in English)", evitar: "avoid (in English)", forca: "strength", crescer: "may grow (px)",
  modelo_fundo: "background remover", recorte_por_cor: "cut out by color", ampliar_previa: "preview zoom",
  ampliado: "save enlarged (×)", recortar: "trim the excess", atualizar_ficha: "update the sheet",
  lado: "image size (px)", modo: "mode", area_arquivo: "area (file)",
};
const EH_NOSSO = (c) => /^CharLab/.test(c || "");
function rotular(no) {
  const en = idioma() === "en";
  const rotulos = en ? ROTULOS_EN : ROTULOS_PT;
  for (const w of no.widgets || []) {
    if (rotulos[w.name]) w.label = rotulos[w.name];
    const caixaTexto = w.inputEl ?? w.element; // caixa grande: a dica cinza seria o nome interno (em português)
    if (caixaTexto?.tagName === "TEXTAREA" && rotulos[w.name]) caixaTexto.placeholder = rotulos[w.name];
    const o = w.options;
    if (!o) continue;
    if (w.type === "combo") o.getOptionLabel = (v) => (idioma() === "en" && OPTIONS_EN[v]) || String(v ?? "");
    if (w.type === "toggle") {
      o.ptOn ??= o.on; o.ptOff ??= o.off;
      o.on = (en && SWITCHES_EN[o.ptOn]) || o.ptOn;
      o.off = (en && SWITCHES_EN[o.ptOff]) || o.ptOff;
    }
  }
  for (const s of [...(no.inputs || []), ...(no.outputs || [])]) if (SLOTS_EN[s.name]) s.label = en ? SLOTS_EN[s.name] : s.name;
}

app.registerExtension({
  name: "CharLab.Campos",
  async nodeCreated(no) {
    if (EH_NOSSO(no.comfyClass)) rotular(no);
    if (!EH_FICHA(no.comfyClass)) return;
    setTimeout(() => ligar(no), 0);
  },
  async loadedGraphNode(no) {
    if (EH_NOSSO(no.comfyClass) || EH_NOSSO(no.type)) rotular(no);
    if (!EH_FICHA(no.comfyClass) && !EH_FICHA(no.type)) return;
    setTimeout(() => ligar(no), 0);
  },
});

let telaLimpaFeita = false;
app.registerExtension({
  name: "CharLab.Instrucoes",
  settings: [{
    id: "CharLab.Portugues", category: ["CharLab", "Language", "Portugues"], name: "Português (Brasil)",
    tooltip: "On: field labels and panel in Portuguese. Off: English. Also switchable in the CharLab panel (EN/PT).",
    type: "boolean", defaultValue: false,
  }, {
    id: "CharLab.TelaLimpa", category: ["CharLab", "Inicio", "TelaLimpa"], name: "Start with an empty canvas / Começar com a tela vazia",
    tooltip: "When ComfyUI does not restore the last workflow (Comfy.Workflow.Persist off), open an empty canvas instead of the sample template.",
    type: "boolean", defaultValue: true,
  }],
  // sem restaurar o último workflow, o ComfyUI abre o modelo de exemplo dele; aqui o primeiro grafo abre vazio
  async afterConfigureGraph() {
    if (telaLimpaFeita) return; telaLimpaFeita = true;
    const valor = (id) => app.extensionManager?.setting?.get?.(id) ?? app.ui?.settings?.getSettingValue?.(id);
    if (valor("CharLab.TelaLimpa") === false || valor("Comfy.Workflow.Persist") !== false || location.hash || /[?&]workflow=/.test(location.search)) return;
    setTimeout(() => { app.graph.clear(); app.graph.setDirtyCanvas(true, true); }, 0);
  },
  async setup() {
    // ícone próprio (lápis desenhando um bonequinho); a máscara segue a cor do tema
    const css = document.createElement("style");
    css.textContent = `.charlab-icon { display: inline-block; width: 1.3em; height: 1.3em; background: currentColor;
      -webkit-mask: url("${new URL("./icon.svg", import.meta.url)}") center / contain no-repeat;
      mask: url("${new URL("./icon.svg", import.meta.url)}") center / contain no-repeat; }`;
    document.head.appendChild(css);
    const em = app.extensionManager;

    if (em?.registerSidebarTab) {
      em.registerSidebarTab({
        id: "charlab",
        icon: "charlab-icon",
        title: "CharLab",
        tooltip: "CharLab: setup and guide",
        type: "custom",
        render: (el) => render(el, { idioma, definirIdioma, usarFicha }),
      });
    }
  },
});
