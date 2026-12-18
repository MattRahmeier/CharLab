// CharLab: the (i) sidebar panel. All panel text (EN and pt-BR) and its rendering live here.
import { app } from "../../scripts/app.js";
import { OPTIONS_EN } from "./options_en.js";

// idioma() / definirIdioma() / usarFicha() belong to charlab.js and arrive through render()
let ctx;
const lang = () => (ctx.idioma() === "en" ? "en" : "pt");
const T = (k) => L[lang()][k];

const esc = (t) => String(t ?? "").replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[c]);
const link = (url, text) => `<a href="${esc(url)}" target="_blank" rel="noopener">${text}</a>`;
const sub = (title, html) => `<details class="charlab-sub"><summary>${title}</summary>${html}</details>`;

const TAG_GROUPS = "https://danbooru.donmai.us/wiki_pages/tag_groups";
const TAGCOMPLETE = "https://github.com/DominikDoom/a1111-sd-webui-tagcomplete";
const COMFY_EXAMPLES = "https://github.com/comfyanonymous/ComfyUI_examples";
const CIVITAI = "https://civitai.com/images";
const KREA2 = "https://huggingface.co/Comfy-Org/Krea-2";

// workflow buttons: the server finds each file by this id
const STARTER = "1";

const L = {
  en: {
    sub: "Characters and sprites inside ComfyUI.",
    setup: "First time? Four steps",
    s1: "Get the models", s1note: "A model is the big file the AI draws with. The panel downloads nothing by itself. Skipped the download during install? Double-click <b>Install CharLab.bat</b> in the CharLab folder, or do it by hand here.",
    s2: "Open the starter workflow", s2note: "A workflow is the ready-made set of boxes (nodes) on the canvas.",
    s2btn: "▶ Create a character",
    s3: "Press <b>Run</b>", s3note: "The defaults already work. Change the text later. The first run is slower, because the models have to load.",
    s4: "Find your images", s4note: "They are saved in <code>output/CharLab/&lt;name&gt;/</code>.", s4btn: "Open the images folder",
    download: "Download", folder: "Open folder", again: "Check again", license: "License",
    ready: "All required models are installed.", missing: "Missing", optional: "optional",
    putIn: (p) => `Save it directly in <code>models/${p}/</code>, keeping the file name.`,
    after: "After adding a file, click <b>Check again</b>. If a node's menu still does not list it, click the canvas and press <b>R</b>.",
    statusError: "Could not check the models. Is ComfyUI still running?",
    openError: "Could not open the folder.",
    more: "More workflows (one click)",
    flows: { "1b": "Create, all in one node", 7: "Create from a description", 2: "Change an outfit (inpaint)",
      3: "Remove background and pixelate", 4: "Create from a reference image", 5: "Train a character", 6: "Create for the library" },
    loading: "loading…", opened: "Opened on the canvas. Now press Run.",
    palettes: "Palettes", library: "Library", prompts: "Saved prompts",
    sections: [
      ["What each node does", `
        <p>The starter workflow is a chain, filled left to right. Change only what you want.</p>
        <ul>
          <li><b>1 · Character</b>: who it is (name, look, body).</li>
          <li><b>2 · Outfit</b>: clothes and <i>amount of clothing</i> (4 = fully dressed, 2 = swimwear).</li>
          <li><b>3 · Pose and scene</b>: pose, action, hands, expression, background place, other characters.</li>
          <li><b>4 · Camera</b>: shot type, angle, what to highlight, lens, filter.</li>
          <li><b>5 · Style and models</b>: <i>image type</i> (sprite, anime or realistic), palette, size, models.</li>
          <li><b>Generate</b>: draws 1 to 4 options.</li>
          <li><b>Remove background</b>, <b>Pixelate</b> (true pixel art), <b>Save PNG</b>: finish the image. Only sprites are pixelated.</li>
        </ul>
        ${sub("Other nodes", `<ul>
          <li><b>Character (all in one)</b>: nodes 1 to 5 in a single box.</li>
          <li><b>Describe</b>: write in your own words and a local AI fills the fields. Needs <code>qwen3vl_4b_fp8_scaled.safetensors</code> in <code>models/text_encoders/</code>.</li>
          <li><b>Reference image</b>: starts from a picture of yours. Use only images you have the right to use.</li>
          <li><b>Load Sprite</b> and <b>Change a part (inpaint)</b>: redraw just a painted area.</li>
          <li><b>Save to Library</b> and <b>Training data</b>: keep a character looking the same.</li>
        </ul>`)}
        ${sub("Change an outfit", `<ol>
          <li>Open <b>Change an outfit</b> and upload a sprite in <b>Load Sprite</b>.</li>
          <li>Right-click that node → <b>Open in MaskEditor</b>. Paint only what should change. Save.</li>
          <li>Fill <i>what to draw</i> and <i>avoid</i> (what was there before). Press Run.</li>
        </ol><p>Everything outside the paint stays pixel for pixel.</p>`)}
        ${sub("Keep the same character", `<ol>
          <li><b>Create for the library</b>: run it a few times.</li>
          <li>In <b>Library</b> below, delete the images that do not look like the character. Keep 10 to 20.</li>
          <li><b>Train a character</b> builds a LoRA (a small model add-on) for it. It can take about an hour on an RTX 3060.</li>
          <li>From then on, pick it in <i>saved character</i>.</li>
        </ol>`)}
        ${sub("Realistic photos", `<p>Set <i>image type</i> to <i>realistic (photo)</i>. It needs the Krea2 model files (<code>models/unet/</code>, <code>text_encoders/</code>, <code>vae/</code>) from ${link(KREA2, "Comfy-Org/Krea-2")}.</p>`)}
        <p class="sub">Node names and hover tips follow ComfyUI's <b>Settings → Language</b>, not the EN/PT switch.</p>`],
      ["How to prompt", `
        <p>A <b>prompt</b> is the text the AI reads. For sprite and anime, use <b>tags</b>: short English keywords, comma separated.</p>
        <p><code>1girl, solo, adult woman, long black hair, red eyes</code></p>
        <p>For <i>realistic</i>, plain sentences work better. CharLab writes them from your fields.</p>
        <ul>
          <li><b>Order:</b> who → look → outfit → pose → place. Earlier words weigh more.</li>
          <li><b>Weight:</b> <code>(red eyes:1.3)</code> makes a tag stronger.</li>
          <li><b><i>avoid</i> field:</b> what you do not want. Wrong hair color? Put <code>green hair</code> there.</li>
          <li><b>Seed</b> (<i>variation number</i>): same seed and same settings give the same image. To compare changes, set <i>control after generate</i> to <i>fixed</i>.</li>
          <li>Prefer the menus for pose, camera and scene: they are already tested.</li>
          <li>Do not contradict yourself (<code>short hair, long hair</code>).</li>
        </ul>
        ${sub("Learn more (external links)", `<ul>
          <li>${link(TAG_GROUPS, "Danbooru tag groups")}: words anime models know (may contain adult content).</li>
          <li>${link(TAGCOMPLETE, "TagComplete")}: tag lists on GitHub.</li>
          <li>${link(COMFY_EXAMPLES, "ComfyUI examples")}: official workflows, including weights.</li>
          <li>${link(CIVITAI, "Civitai gallery")}: open an image to see its prompt.</li>
        </ul>`)}`],
      ["Troubleshooting", `
        ${sub("A node is missing or red", `<p>Close ComfyUI completely and open it again. Still red? Run <b>Install CharLab.bat</b> again, update ComfyUI, and look for <code>[CharLab]</code> lines in ComfyUI's log.</p>`)}
        ${sub("A model is missing", `<p>Step 1 above shows which one. The file name must match exactly and sit in the folder itself, not in a subfolder. Or pick another installed model in node 5.</p>`)}
        ${sub("Black, blank or cut-off image", `<ul>
          <li>Check that the model downloads finished.</li>
          <li>Transparent areas can look black in some viewers.</li>
          <li>Parts of the character vanished? Change <i>background color</i> in node 5 and run again.</li>
          <li>Out of memory: ask for fewer options and close other programs.</li>
        </ul>`)}
        ${sub("Refused for safety", `<p>CharLab draws <b>adults only</b>, and this cannot be turned off. It refuses text that mentions a minor or an age under 18, and some outfits and scenes when there is little clothing. The error names the word: remove it and describe an adult.</p>`)}`],
      ["Using CharLab with another AI", `
        <p>An assistant such as a chatbot can write the fields or run CharLab for you. Give it the file <b>LLM.md</b> from the CharLab folder.</p>
        <p><button data-folder="charlab">Open the CharLab folder</button></p>`],
    ],
    paletteHtml: `<p>Pick colors in <i>colors (palette)</i>: free, a console (Game Boy, NES, SNES...) or a palette file.</p>
      <p><b>Add your own</b> (.hex, .gpl, .pal, .txt, or an image with the colors):</p>`,
    sending: "sending…", paletteOk: (n, c) => `${n} (${c} colors) is now in <i>colors (palette)</i>.`,
    paletteError: "Could not read that file. Use .hex, .gpl, .pal, .txt or an image with at most 256 colors.",
    libEmpty: "Empty. Use the <b>Create for the library</b> workflow.", images: "images", trained: "LoRA trained",
    canTrain: "ready to train", keep: "keep 10 to 20", trigger: "trigger word", del: "Delete this training image",
    libError: "Could not read the library: ",
    noPrompts: "Nothing yet. Each run of <b>Generate</b> saves the fields and prompts in <code>output/CharLab/prompts/&lt;name&gt;/</code>.",
    folderLabel: "Folder", useHelp: "<b>Use</b> fills the <b>Character (all in one)</b> node and the seed.",
    exportBtn: "Export prompts (.txt)…", use: "Use", copy: "Copy prompt", copied: "Prompt copied.", negative: "NEGATIVE",
    promptsError: "Could not read the saved prompts: ",
    expTitle: "Export prompts", expNeg: "include negative prompt", expOne: "one file per prompt", expAll: "select all",
    expGo: "Download .txt", cancel: "Cancel",
  },
  pt: {
    sub: "Personagens e sprites dentro do ComfyUI.",
    setup: "Primeira vez? São quatro passos",
    s1: "Baixe os modelos", s1note: "Modelo é o arquivo grande que a IA usa para desenhar. O painel não baixa nada sozinho. Pulou o download na instalação? Dê dois cliques em <b>Install CharLab.bat</b>, na pasta do CharLab, ou faça à mão aqui.",
    s2: "Abra o workflow inicial", s2note: "Workflow é o conjunto pronto de caixas (nós) na tela.",
    s2btn: "▶ Criar personagem",
    s3: "Clique em <b>Executar</b> (Run)", s3note: "Os valores padrão já funcionam; mude os textos depois. A primeira vez demora mais, porque os modelos precisam carregar.",
    s4: "Veja suas imagens", s4note: "Elas ficam em <code>output/CharLab/&lt;nome&gt;/</code>.", s4btn: "Abrir a pasta das imagens",
    download: "Baixar", folder: "Abrir pasta", again: "Verificar de novo", license: "Licença",
    ready: "Todos os modelos necessários estão instalados.", missing: "Falta", optional: "opcional",
    putIn: (p) => `Salve direto em <code>models/${p}/</code>, sem mudar o nome.`,
    after: "Depois de pôr um arquivo, clique em <b>Verificar de novo</b>. Se ele ainda não aparecer no menu do nó, clique na tela e aperte <b>R</b>.",
    statusError: "Não deu para verificar os modelos. O ComfyUI continua aberto?",
    openError: "Não deu para abrir a pasta.",
    more: "Outros workflows (um clique)",
    flows: { "1b": "Criar, tudo em um nó", 7: "Criar a partir de uma descrição", 2: "Trocar a roupa (inpaint)",
      3: "Tirar o fundo e pixelar", 4: "Criar a partir de uma imagem de referência", 5: "Treinar personagem", 6: "Criar para a biblioteca" },
    loading: "carregando…", opened: "Aberto na tela. Agora é só executar.",
    palettes: "Paletas", library: "Biblioteca", prompts: "Prompts salvos",
    sections: [
      ["O que cada nó faz", `
        <p>O workflow inicial é uma fila, preenchida da esquerda para a direita. Mexa só no que quiser.</p>
        <ul>
          <li><b>1 · Personagem</b>: quem é (nome, aparência, corpo).</li>
          <li><b>2 · Roupa</b>: a roupa e a <i>quantidade de roupa</i> (4 = vestido, 2 = roupa de banho).</li>
          <li><b>3 · Pose e cena</b>: pose, ação, mãos, expressão, cenário e outros personagens.</li>
          <li><b>4 · Câmera</b>: tipo de foto, ângulo, destaque, lente, filtro.</li>
          <li><b>5 · Estilo e modelos</b>: <i>tipo de imagem</i> (sprite, anime ou realista), paleta, tamanho, modelos.</li>
          <li><b>Gerar</b>: desenha de 1 a 4 opções.</li>
          <li><b>Tirar o fundo</b>, <b>Virar pixel art</b> e <b>Salvar PNG</b>: finalizam a imagem. Só o sprite é pixelado.</li>
        </ul>
        ${sub("Os outros nós", `<ul>
          <li><b>Personagem (tudo em um)</b>: os nós 1 a 5 numa caixa só.</li>
          <li><b>Descrever</b>: escreva com suas palavras e uma IA local preenche os campos. Precisa do <code>qwen3vl_4b_fp8_scaled.safetensors</code> em <code>models/text_encoders/</code>.</li>
          <li><b>Imagem de referência</b>: parte de uma imagem sua. Use só o que você tem direito de usar.</li>
          <li><b>Carregar Sprite</b> e <b>Trocar uma parte (inpaint)</b>: redesenham só a área pintada.</li>
          <li><b>Guardar na Biblioteca</b> e <b>Material de treino</b>: mantêm o personagem sempre igual.</li>
        </ul>`)}
        ${sub("Trocar a roupa", `<ol>
          <li>Abra <b>Trocar a roupa</b> e envie um sprite no <b>Carregar Sprite</b>.</li>
          <li>Botão direito no nó → <b>Abrir no Editor de Máscara</b>. Pinte só o que deve mudar e salve.</li>
          <li>Preencha <i>o que desenhar</i> e <i>evitar</i> (o que havia antes). Execute.</li>
        </ol><p>Fora da pintura, nada muda: nem um pixel.</p>`)}
        ${sub("Manter o mesmo personagem", `<ol>
          <li><b>Criar para a biblioteca</b>: execute algumas vezes.</li>
          <li>Em <b>Biblioteca</b>, abaixo, apague o que não se parece com o personagem. Fique com 10 a 20 imagens.</li>
          <li><b>Treinar personagem</b> cria uma LoRA (um pequeno complemento do modelo) só dele. Pode levar cerca de uma hora numa RTX 3060.</li>
          <li>Depois é só escolhê-lo em <i>personagem guardado</i>.</li>
        </ol>`)}
        ${sub("Fotos realistas", `<p>Em <i>tipo de imagem</i>, escolha <i>realista (foto)</i>. É preciso ter os arquivos do Krea2 (<code>models/unet/</code>, <code>text_encoders/</code>, <code>vae/</code>), de ${link(KREA2, "Comfy-Org/Krea-2")}.</p>`)}
        <p class="sub">Os nomes dos nós e as dicas ao passar o mouse seguem o idioma do ComfyUI (<b>Settings → Language</b>), não o botão EN/PT.</p>`],
      ["Como escrever prompts", `
        <p><b>Prompt</b> é o texto que a IA lê. No sprite e no anime, use <b>tags</b>: palavras-chave curtas, em inglês, separadas por vírgula.</p>
        <p><code>1girl, solo, adult woman, long black hair, red eyes</code></p>
        <p>No <i>realista</i>, frases funcionam melhor, e o CharLab as monta a partir dos campos.</p>
        <ul>
          <li><b>Ordem:</b> quem → aparência → roupa → pose → lugar. O que vem antes pesa mais.</li>
          <li><b>Peso:</b> <code>(red eyes:1.3)</code> reforça uma tag.</li>
          <li><b>Campo <i>evitar</i>:</b> o que você não quer. Cabelo saiu da cor errada? Ponha <code>green hair</code> ali.</li>
          <li><b>Seed</b> (<i>número da variação</i>): mesma seed e mesmos ajustes dão a mesma imagem. Para comparar mudanças, ponha <i>control after generate</i> em <i>fixed</i>.</li>
          <li>Para pose, câmera e cenário, prefira os menus: já foram testados.</li>
          <li>Não se contradiga (<code>short hair, long hair</code>).</li>
        </ul>
        ${sub("Para ir além (links externos, em inglês)", `<ul>
          <li>${link(TAG_GROUPS, "Grupos de tags do Danbooru")}: o vocabulário dos modelos de anime (pode ter conteúdo adulto).</li>
          <li>${link(TAGCOMPLETE, "TagComplete")}: listas de tags no GitHub.</li>
          <li>${link(COMFY_EXAMPLES, "Exemplos do ComfyUI")}: workflows oficiais, inclusive com pesos.</li>
          <li>${link(CIVITAI, "Galeria do Civitai")}: abra uma imagem para ver o prompt dela.</li>
        </ul>`)}`],
      ["Deu problema?", `
        ${sub("Um nó sumiu ou está vermelho", `<p>Feche o ComfyUI por completo e abra de novo. Continua vermelho? Rode o <b>Install CharLab.bat</b> outra vez, atualize o ComfyUI e procure linhas com <code>[CharLab]</code> no log.</p>`)}
        ${sub("Falta um modelo", `<p>O passo 1, acima, mostra qual. O nome do arquivo tem de ser idêntico, e ele deve ficar na própria pasta, não numa subpasta. Ou escolha outro modelo instalado no nó 5.</p>`)}
        ${sub("Imagem preta, vazia ou cortada", `<ul>
          <li>Confira se o download dos modelos terminou.</li>
          <li>Em alguns visualizadores, o transparente aparece preto.</li>
          <li>Sumiram pedaços do personagem? Mude a <i>cor do fundo</i> no nó 5 e execute de novo.</li>
          <li>Faltou memória: peça menos opções e feche outros programas.</li>
        </ul>`)}
        ${sub("Recusado por segurança", `<p>O CharLab só desenha <b>adultos</b>, e isso não pode ser desligado. Ele recusa textos que citem menor de idade ou idade abaixo de 18, além de algumas roupas e cenários quando há pouca roupa. O erro mostra a palavra: tire-a e descreva um adulto.</p>`)}`],
      ["Usar com outra IA", `
        <p>Um assistente, como um chatbot, pode preencher os campos ou usar o CharLab por você. Entregue a ele o arquivo <b>LLM.md</b>, da pasta do CharLab.</p>
        <p><button data-folder="charlab">Abrir a pasta do CharLab</button></p>`],
    ],
    paletteHtml: `<p>Escolha as cores em <i>cores (paleta)</i>: livres, de um console (Game Boy, NES, SNES...) ou de um arquivo de paleta.</p>
      <p><b>Adicione a sua</b> (.hex, .gpl, .pal, .txt ou uma imagem com as cores):</p>`,
    sending: "enviando…", paletteOk: (n, c) => `${n} (${c} cores) já está em <i>cores (paleta)</i>.`,
    paletteError: "Não deu para ler o arquivo. Use .hex, .gpl, .pal, .txt ou uma imagem com até 256 cores.",
    libEmpty: "Vazia. Use o workflow <b>Criar para a biblioteca</b>.", images: "imagens", trained: "LoRA treinada",
    canTrain: "pronto para treinar", keep: "junte de 10 a 20", trigger: "gatilho", del: "Apagar esta imagem do treino",
    libError: "Não deu para ler a biblioteca: ",
    noPrompts: "Nada ainda. Cada execução do <b>Gerar</b> salva os campos e os prompts em <code>output/CharLab/prompts/&lt;nome&gt;/</code>.",
    folderLabel: "Pasta", useHelp: "<b>Usar</b> preenche o nó <b>Personagem (tudo em um)</b> e a seed.",
    exportBtn: "Exportar prompts (.txt)…", use: "Usar", copy: "Copiar prompt", copied: "Prompt copiado.", negative: "NEGATIVO",
    promptsError: "Não deu para ler os prompts salvos: ",
    expTitle: "Exportar prompts", expNeg: "incluir o negativo", expOne: "um arquivo por prompt", expAll: "marcar todos",
    expGo: "Baixar .txt", cancel: "Cancelar",
  },
};

// the server sends role and license in Portuguese; translate by file name
const MODEL_EN = {
  "animagine-xl-4.0-opt.safetensors": ["Drawing model", "CreativeML OpenRAIL++-M (commercial use allowed, with the license's use restrictions)"],
  "pixel-art-xl.safetensors": ["Pixel art add-on", "CreativeML OpenRAIL-M"],
  "birefnet.safetensors": ["Background remover", "MIT (BiRefNet)"],
};

function estilo() {
  if (document.getElementById("charlab-estilo")) return;
  const s = document.createElement("style");
  s.id = "charlab-estilo";
  s.textContent = `
    .charlab { padding: 10px 12px; font-size: 13px; line-height: 1.45; color: var(--fg-color); overflow-y: auto; height: 100%; box-sizing: border-box; }
    .charlab h2 { font-size: 15px; margin: 0 0 2px; display: flex; justify-content: space-between; align-items: center; }
    .charlab h3 { font-size: 13px; margin: 0 0 6px; }
    .charlab .sub { opacity: .7; margin: 0 0 8px; }
    .charlab details { border-top: 1px solid var(--border-color); padding: 6px 0; }
    .charlab summary { cursor: pointer; font-weight: 600; }
    .charlab details.charlab-sub { border: 0; padding: 2px 0 2px 4px; }
    .charlab ol, .charlab ul { padding-left: 18px; margin: 6px 0; }
    .charlab code { font-size: 12px; overflow-wrap: anywhere; }
    .charlab a { text-decoration: underline; }
    .charlab button { cursor: pointer; font-size: 12px; padding: 3px 8px; border: 1px solid var(--border-color); border-radius: 4px;
      background: var(--comfy-input-bg, transparent); color: inherit; }
    .charlab button.grande { display: block; width: 100%; font-size: 13px; font-weight: 700; padding: 8px; }
    .charlab .charlab-fluxos button { display: block; width: 100%; text-align: left; margin: 4px 0 0; }
    .charlab-lang { display: inline-flex; border: 1px solid var(--border-color); border-radius: 12px; overflow: hidden; }
    .charlab .charlab-lang button { border: 0; border-radius: 0; background: none; padding: 1px 9px; font-size: 11px; opacity: .6; }
    .charlab .charlab-lang button.on { background: var(--fg-color); color: var(--bg-color); opacity: 1; }
    .charlab-inicio { margin: 8px 0; padding: 8px; border: 1px solid var(--border-color); border-radius: 6px; }
    .charlab .charlab-inicio > ol > li { margin-bottom: 10px; }
    .charlab-inicio p { margin: 2px 0 4px; }
    .charlab .charlab-modelo { margin: 0 0 6px; }
    .charlab .ok { color: #6fcf6f; } .charlab .falta { color: #ff7b72; }
    .charlab .charlab-grade { display: grid; grid-template-columns: repeat(auto-fill, minmax(64px, 1fr)); gap: 4px; }
    .charlab .charlab-cel { position: relative; }
    .charlab .charlab-cel img { width: 100%; aspect-ratio: 1; object-fit: cover; border-radius: 4px; display: block; }
    .charlab .charlab-cel button { position: absolute; top: 2px; right: 2px; border: 0; border-radius: 50%; width: 20px;
      height: 20px; padding: 0; background: rgba(0,0,0,.65); color: #fff; font-size: 11px; line-height: 20px; }
    .charlab .charlab-prompt { border-bottom: 1px solid var(--border-color); padding: 4px 0 6px; }
    .charlab .charlab-prompt p { margin: 0 0 4px; }`;
  document.head.appendChild(s);
}

async function abrirPasta(pasta, msg) {
  try {
    const r = await fetch("/charlab/open", { method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ folder: pasta }) });
    if (!r.ok) throw new Error(r.statusText);
    msg.textContent = "";
  } catch (e) {
    msg.innerHTML = `<span class="falta">✖</span> ${T("openError")}`;
  }
}

async function abrirFluxo(id, msg) {
  msg.textContent = T("loading");
  try {
    const r = await fetch(`/charlab/workflow?id=${encodeURIComponent(id)}`);
    if (!r.ok) throw new Error(r.statusText);
    await app.loadGraphData(await r.json());
    msg.innerHTML = `<span class="ok">✔</span> ${T("opened")}`;
  } catch (e) {
    msg.innerHTML = `<span class="falta">✖</span> ${esc(e.message || e)}`;
  }
}

// every "Open folder" button reports into the panel's one folder message
function ligarPastas(el, msg) {
  el.querySelectorAll("button[data-folder]").forEach((bt) => bt.addEventListener("click", () => abrirPasta(bt.dataset.folder, msg)));
}

function linhaModelo(m) {
  const en = lang() === "en";
  const [papel, licenca] = (en && MODEL_EN[m.arquivo]) || [m.papel, m.licenca];
  const nome = `${esc(papel)}${m.opcional ? ` (${T("optional")})` : ""}`;
  if (m.instalado) return `<div class="charlab-modelo" title="${esc(`${T("license")}: ${licenca}`)}"><span class="ok">✔</span> ${nome}</div>`;
  // some links carry a note after the address (e.g. which version to pick)
  const [url] = m.link.split(" ");
  return `<div class="charlab-modelo"><span class="falta">✖ ${T("missing")}:</span> <b>${nome}</b><br><code>${esc(m.arquivo)}</code>
    ${url === m.link ? "" : "(v1_sdxl)"}<br>${link(url, `${T("download")} ↗`)} <button data-folder="${esc(m.pasta)}">${T("folder")}</button>
    <br><span class="sub">${T("putIn")(esc(m.pasta))} ${T("license")}: ${esc(licenca)}</span></div>`;
}

async function modelos(el, msg) {
  el.textContent = T("loading");
  try {
    const { modelos: lista } = await (await fetch("/charlab/status")).json();
    const pronto = lista.every((m) => m.instalado || m.opcional);
    const opcionais = lista.filter((m) => m.opcional && !m.instalado);
    el.innerHTML = (pronto ? `<p><span class="ok">✔</span> ${T("ready")}</p>` : `<p class="sub">${T("s1note")}</p>`)
      + lista.filter((m) => !opcionais.includes(m)).map(linhaModelo).join("")
      + (opcionais.length ? sub(T("optional"), opcionais.map(linhaModelo).join("")) : "")
      + (pronto ? "" : `<p class="sub">${T("after")}</p>`)
      + `<button class="again">${T("again")}</button>`;
    ligarPastas(el, msg);
    el.querySelector(".again").addEventListener("click", async () => {
      await app.refreshComboInNodes?.();
      modelos(el, msg);
    });
  } catch (e) {
    el.innerHTML = `<p class="falta">${T("statusError")}</p><button class="again">${T("again")}</button>`;
    el.querySelector(".again").addEventListener("click", () => modelos(el, msg));
  }
}

async function biblioteca(el) {
  try {
    const d = await (await fetch("/charlab/biblioteca")).json();
    if (!d.personagens.length) {
      el.innerHTML = `<p class="sub">${T("libEmpty")}</p>`;
      return;
    }
    el.innerHTML = "";
    for (const p of d.personagens) {
      const bloco = document.createElement("div");
      const pronto = p.imagens.length >= 10;
      bloco.innerHTML = `<p><b>${esc(p.nome)}</b> · ${p.imagens.length} ${T("images")}
        · ${p.lora ? `<span class="ok">${T("trained")}</span>` : T(pronto ? "canTrain" : "keep")}
        <br><span class="sub">${T("trigger")}: <code>${esc(p.gatilho)}</code></span></p><div class="charlab-grade"></div>`;
      const grade = bloco.querySelector(".charlab-grade");
      for (const arq of p.imagens) {
        const cel = document.createElement("div");
        cel.className = "charlab-cel";
        const q = `slug=${encodeURIComponent(p.slug)}&arquivo=${encodeURIComponent(arq)}`;
        cel.innerHTML = `<img src="/charlab/biblioteca/imagem?${q}" loading="lazy" title="${esc(arq)}">
          <button title="${T("del")}" aria-label="${T("del")}">✖</button>`;
        cel.querySelector("button").addEventListener("click", async () => {
          const r = await fetch("/charlab/biblioteca/apagar", { method: "POST", headers: { "Content-Type": "application/json" },
            body: JSON.stringify({ slug: p.slug, arquivo: arq }) });
          if (r.ok) cel.remove();
        });
        grade.appendChild(cel);
      }
      el.appendChild(bloco);
    }
  } catch (e) {
    el.textContent = T("libError") + e;
  }
}

// Caixa de diálogo: escolhe quais prompts levar e baixa um .txt (um arquivo com todos, ou um por prompt)
function dialogoExportar(itens) {
  const negativo = T("negative");
  const dlg = document.createElement("dialog");
  dlg.className = "charlab";
  dlg.style.cssText = "max-width:560px;height:auto;max-height:80vh;overflow:auto;border-radius:8px;padding:16px";
  dlg.innerHTML = `<h3>${T("expTitle")}</h3>
    <label><input type="checkbox" class="todos" checked> ${T("expAll")}</label><br>
    <label><input type="checkbox" class="neg" checked> ${T("expNeg")}</label>
    <label><input type="checkbox" class="um"> ${T("expOne")}</label>
    <div class="lista"></div>
    <p><button class="baixar">${T("expGo")}</button> <button class="cancelar">${T("cancel")}</button></p>`;
  const lista = dlg.querySelector(".lista");
  itens.forEach((it, i) => {
    const l = document.createElement("label");
    l.style.display = "block";
    l.innerHTML = `<input type="checkbox" checked data-i="${i}"> ${esc(it.nome)} · ${esc((it.data || "").replace("T", " "))} · seed ${esc(it.seed)}`;
    lista.appendChild(l);
  });
  dlg.querySelector(".todos").addEventListener("change", (ev) => lista.querySelectorAll("input").forEach((c) => (c.checked = ev.target.checked)));
  dlg.querySelector(".cancelar").addEventListener("click", () => dlg.close());
  dlg.addEventListener("close", () => dlg.remove());
  dlg.querySelector(".baixar").addEventListener("click", () => {
    const sel = [...lista.querySelectorAll("input:checked")].map((c) => itens[+c.dataset.i]);
    const neg = dlg.querySelector(".neg").checked;
    const texto = (it) => `${it.nome} · seed ${it.seed}
${it.positivo}${neg ? `

${negativo}
${it.negativo}` : ""}
`;
    const baixar = (nome, conteudo) => {
      const a = document.createElement("a");
      a.href = URL.createObjectURL(new Blob([conteudo], { type: "text/plain;charset=utf-8" }));
      a.download = nome;
      a.click();
      setTimeout(() => URL.revokeObjectURL(a.href), 1000);
    };
    if (dlg.querySelector(".um").checked) sel.forEach((it) => baixar(`${it.arquivo.replace("/", "_").replace(/\.json$/, "")}.txt`, texto(it)));
    else if (sel.length) baixar("charlab-prompts.txt", sel.map(texto).join(`
----------

`));
    dlg.close();
  });
  document.body.appendChild(dlg);
  dlg.showModal();
}

async function promptsSalvos(el) {
  try {
    const d = await (await fetch("/charlab/prompts")).json();
    if (!d.prompts.length) {
      el.innerHTML = `<p class="sub">${T("noPrompts")}</p>`;
      return;
    }
    el.innerHTML = `<p class="sub">${T("folderLabel")}: <code>${esc(d.pasta)}</code>. ${T("useHelp")}</p>
      <p class="charlab-msg sub" aria-live="polite"></p>`;
    const msg = el.querySelector(".charlab-msg");
    const exp = document.createElement("button");
    exp.textContent = T("exportBtn");
    exp.addEventListener("click", () => dialogoExportar(d.prompts));
    el.appendChild(exp);
    for (const it of d.prompts) {
      const f = it.ficha || {};
      // saved menu values are Portuguese; hide the defaults and show the rest in the panel's language
      const resumo = [f.enquadramento, f.pose_corpo, f.angulo, f.grupo]
        .filter((x) => x && !["da ficha", "automático", "1 personagem"].some((p) => String(x).startsWith(p)))
        .map((x) => (lang() === "en" && OPTIONS_EN[x]) || x).join(" · ");
      const bloco = document.createElement("div");
      bloco.className = "charlab-prompt";
      bloco.innerHTML = `<p><b>${esc(it.nome)}</b> · ${esc((it.data || "").replace("T", " "))} · seed ${esc(it.seed)}<br>
        <span class="sub">${esc(resumo)}</span><br>
        <span class="sub" title="${esc(it.positivo)}">${esc((it.positivo || "").slice(0, 140))}…</span></p>
        <button class="usar">${T("use")}</button> <button class="copiar">${T("copy")}</button>`;
      bloco.querySelector(".usar").addEventListener("click", () => { msg.textContent = ctx.usarFicha(it); });
      bloco.querySelector(".copiar").addEventListener("click", async () => {
        await navigator.clipboard?.writeText(`${it.positivo}

${T("negative")}: ${it.negativo}`);
        msg.textContent = T("copied");
      });
      el.appendChild(bloco);
    }
  } catch (e) {
    el.textContent = T("promptsError") + e;
  }
}

function secao(titulo, html) {
  const d = document.createElement("details");
  d.innerHTML = `<summary>${titulo}</summary>${html}`;
  return d;
}

export function render(el, contexto) {
  ctx = contexto;
  estilo();
  el.innerHTML = "";
  const raiz = document.createElement("div");
  raiz.className = "charlab";
  const en = lang() === "en";
  raiz.innerHTML = `<h2>CharLab
      <span class="charlab-lang" title="Language / Idioma">
        <button data-l="en" class="${en ? "on" : ""}" aria-pressed="${en}">EN</button><button data-l="pt" class="${en ? "" : "on"}" aria-pressed="${!en}">PT</button>
      </span></h2><p class="sub">${T("sub")}</p>
    <p class="charlab-pasta sub" aria-live="polite"></p>`;
  raiz.querySelectorAll(".charlab-lang button").forEach((bt) => bt.addEventListener("click", () => {
    ctx.definirIdioma(bt.dataset.l === "pt");
    render(el, ctx);
  }));
  const msgPasta = raiz.querySelector(".charlab-pasta");

  const inicio = document.createElement("div");
  inicio.className = "charlab-inicio";
  inicio.innerHTML = `<h3>${T("setup")}</h3><ol>
      <li><b>${T("s1")}</b><div class="charlab-modelos"></div></li>
      <li><b>${T("s2")}</b><p class="sub">${T("s2note")}</p><button class="grande" data-id="${STARTER}">${T("s2btn")}</button>
        <p class="charlab-msg sub" aria-live="polite"></p></li>
      <li>${T("s3")}<p class="sub">${T("s3note")}</p></li>
      <li><b>${T("s4")}</b><p class="sub">${T("s4note")}</p><button data-folder="output">${T("s4btn")}</button></li>
    </ol>`;
  raiz.appendChild(inicio);
  // "1b" is not a number, so the order is spelled out
  const fluxos = secao(T("more"), `<div class="charlab-fluxos">${["1b", "7", "2", "3", "4", "5", "6"]
    .map((id) => `<button data-id="${id}">${T("flows")[id]}</button>`).join("")}</div><p class="charlab-msg sub" aria-live="polite"></p>`);
  raiz.appendChild(fluxos);
  for (const bloco of [inicio, fluxos]) {
    bloco.querySelectorAll("button[data-id]").forEach((bt) => bt.addEventListener("click",
      () => abrirFluxo(bt.dataset.id, bloco.querySelector(".charlab-msg"))));
  }

  for (const [titulo, html] of T("sections")) raiz.appendChild(secao(titulo, html));

  const p = secao(T("palettes"), `${T("paletteHtml")}
    <input type="file" class="charlab-arquivo" accept=".hex,.gpl,.pal,.txt,.png,.gif,.bmp">
    <p class="charlab-msg sub" aria-live="polite"></p>`);
  p.querySelector(".charlab-arquivo").addEventListener("change", async (ev) => {
    const msg = p.querySelector(".charlab-msg");
    const arq = ev.target.files?.[0];
    if (!arq) return;
    const fd = new FormData();
    fd.append("arquivo", arq, arq.name);
    msg.textContent = T("sending");
    try {
      const r = await fetch("/charlab/paleta", { method: "POST", body: fd });
      const d = await r.json();
      if (!r.ok) throw new Error(d.erro || r.statusText);
      await app.refreshComboInNodes?.();
      msg.innerHTML = `<span class="ok">✔</span> ${T("paletteOk")(esc(d.paleta), d.cores)}`;
    } catch (e) {
      // server errors are Portuguese only
      msg.innerHTML = `<span class="falta">✖</span> ${lang() === "en" ? T("paletteError") : esc(e.message)}`;
    }
    ev.target.value = "";
  });
  raiz.appendChild(p);
  for (const [titulo, carregar] of [[T("library"), biblioteca], [T("prompts"), promptsSalvos]]) {
    const d = secao(titulo, `<div>${T("loading")}</div>`);
    d.addEventListener("toggle", () => d.open && carregar(d.querySelector("div")));
    raiz.appendChild(d);
  }
  ligarPastas(raiz, msgPasta);
  el.appendChild(raiz);
  modelos(raiz.querySelector(".charlab-modelos"), msgPasta);
}
