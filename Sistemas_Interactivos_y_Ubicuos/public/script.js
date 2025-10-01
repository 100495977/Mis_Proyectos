import { Chess } from "/chess.js";
import { Chessground } from "/chessground.js";

const boardElement = document.getElementById("board");
const statusElement = document.getElementById("status");
const movesList = document.getElementById("moves");
const moveMessages = document.getElementById("moveMessages");
const voiceButton = document.getElementById('voiceButton');

// Inicializar Chess.js
const game = new Chess();

// Inicializar Chessground
const cg = Chessground(boardElement, {
    draggable: { enabled: true },
    movable: {
        color: "white",
        free: false,
        dests: getValidMoves(),
        events: {
            after: (orig, dest) => handleMove(orig, dest)
        }
    },
    highlight: { lastMove: true, check: true }
});


const voiceCommands = {
    'a1': 'a1', 'a2': 'a2', /* ... */ 'h8': 'h8',
    'torre': 'r', 'caballo': 'n', 'alfil': 'b', 'reina': 'q', 'rey': 'k', 'peón': 'p',
    'mueve': 'move', 'a': 'to', 'captura': 'takes', 'enroque corto': 'O-O', 'enroque largo': 'O-O-O',
    'jaque': '+', 'jaque mate': '#', 'deshacer': 'undo',
    'leer': 'read',
    'me': 'i', 'rindo': 'rendicion',
    'tablas': 'empate', 
    'mover': 'move', 'capturar': 'takes', 'dama': 'q', 'peon': 'p'
};

const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

let isListening = false;

if (SpeechRecognition) {
    const recognition = new SpeechRecognition();
    recognition.lang = 'es-ES';
    recognition.interimResults = false;
    recognition.maxAlternatives = 1;

    voiceButton.addEventListener('click', () => {
        if (isListening) {
            recognition.stop();
            isListening = false;
            voiceButton.textContent = 'Activar Voz';
        } else {
            recognition.start();
            isListening = true;
            voiceButton.textContent = 'Escuchando...';
        }
    });

    recognition.onresult = (event) => {
        const transcript = event.results[0][0].transcript;
        console.log('[DEBUG] Texto reconocido:', transcript);
        voiceButton.textContent = 'Activar Voz';
        isListening = false;
        processVoiceCommand(transcript);
    };

    recognition.onerror = (event) => {
        console.error('[ERROR] Error en reconocimiento de voz:', event.error);
        voiceButton.textContent = 'Activar Voz';
        isListening = false;
        moveMessages.innerHTML += `<p style="color: red;">Error en reconocimiento de voz: ${event.error}</p>`;
        announceMove({ color: "w", san: `Error: ${event.error}` });
    };

    recognition.onend = () => {
        if (isListening) {
            setTimeout(() => {
                try {
                    recognition.start();
                } catch (error) {
                    console.error('[ERROR] Error al reiniciar reconocimiento:', error);
                    moveMessages.innerHTML += `<p style="color: red;">Error al reiniciar reconocimiento</p>`;
                    announceMove({ color: "w", san: "Error al reiniciar reconocimiento" });
                    isListening = false;
                    voiceButton.textContent = 'Activar Voz';
                }
            }, 500);
        } else {
            voiceButton.textContent = 'Activar Voz';
        }
    };
} else {
    voiceButton.disabled = true;
    voiceButton.textContent = 'Voz no soportada';
    moveMessages.innerHTML += `<p style="color: red;">Tu navegador no soporta reconocimiento de voz</p>`;
    announceMove({ color: "w", san: "Navegador no soporta reconocimiento de voz" });
}

// Inicializar el sistema de voces al cargar la página
function initSpeechSynthesis() {
    const synth = window.speechSynthesis;
    
    // Intentar precalgar las voces
    synth.getVoices();
    
    // Registrar evento para cuando las voces estén disponibles
    if (synth.onvoiceschanged !== undefined) {
        synth.onvoiceschanged = function() {
            const voices = synth.getVoices();
            console.log(`Voces cargadas: ${voices.length} disponibles`);
            
            // Opcional: anunciar que el juego está listo
            const utterance = new SpeechSynthesisUtterance("ChessTalk está listo. Blancas comienzan.");
            utterance.lang = "es-ES";
            
            const spanishVoices = voices.filter(voice => voice.lang.includes('es'));
            if (spanishVoices.length > 0) {
                utterance.voice = spanishVoices[0];
                synth.speak(utterance);
            }
        };
    }
}

function getValidMoves() {
    const dests = new Map();
    game.board().forEach((row, y) => {
        row.forEach((piece, x) => {
            if (piece && piece.color === game.turn()) {
                const square = String.fromCharCode(97 + x) + (8 - y);
                const moves = game.moves({ square, verbose: true });
                if (moves.length) {
                    dests.set(square, moves.map(m => m.to));
                }
            }
        });
    });
    return dests;
}

function handleMove(orig, dest) {
    const move = game.move({ from: orig, to: dest, promotion: "q" });

    if (move) {
        cg.set({
            fen: game.fen(),
            turnColor: game.turn() === "w" ? "white" : "black",
            movable: {
                color: game.turn() === "w" ? "white" : "black",
                dests: getValidMoves()
            }
        });

        updateStatus();
        updateMoveList();
        updateMoveMessages(move);
        announceMove(move);
        console.log("[DEBUG] Nuevo FEN:", game.fen());
    } else {
        cg.set({ fen: game.fen() });
    }
}

// Función para anunciar movimientos por voz
function announceMove(move) {
    const synth = window.speechSynthesis;
    const utterance = new SpeechSynthesisUtterance();
    utterance.lang = "es-ES";
    utterance.text = `${move.color === "w" ? "Jugador 1" : "Jugador 2"} hizo el movimiento ${move.san}`;
    utterance.pitch = 1.2;
    utterance.volume = 1.0; // Asegurar volumen al máximo
    utterance.rate = 0.9; // Hablar un poco más lento para mejor claridad
    
    // Obtener voces y configurar después de que estén disponibles
    let voices = synth.getVoices();
    if (voices.length === 0) {
        // Si las voces no están listas, esperar el evento voiceschanged
        synth.onvoiceschanged = function() {
            voices = synth.getVoices();
            setVoiceAndSpeak();
        };
    } else {
        setVoiceAndSpeak();
    }
    
    function setVoiceAndSpeak() {
        // Filtrar voces en español
        const spanishVoices = voices.filter(voice => voice.lang.includes('es'));
        
        // Intentar encontrar voces de Google primero, luego cualquier voz española
        const preferredVoice = spanishVoices.find(voice => voice.name.includes('Google')) || 
                              spanishVoices[0] || 
                              voices[0]; // Última opción: cualquier voz
        
        if (preferredVoice) {
            utterance.voice = preferredVoice;
            console.log(`Usando voz: ${preferredVoice.name} (${preferredVoice.lang})`);
        } else {
            console.warn("No se encontraron voces adecuadas para español");
        }
        
        // Cancelar cualquier síntesis anterior y hablar
        synth.cancel();
        synth.speak(utterance);
    }
}

// Función para anunciar estados criticos por voz
function announceState(move) {
    const synth = window.speechSynthesis;
    const utterance = new SpeechSynthesisUtterance();
    utterance.lang = "es-ES";
    utterance.text = `${move.color === "w" ? "Jugador 1" : "Jugador 2"}  ${move.san}`;
    utterance.pitch = 1.2;
    utterance.volume = 1.0; // Asegurar volumen al máximo
    utterance.rate = 0.9; // Hablar un poco más lento para mejor claridad
    
    // Obtener voces y configurar después de que estén disponibles
    let voices = synth.getVoices();
    if (voices.length === 0) {
        // Si las voces no están listas, esperar el evento voiceschanged
        synth.onvoiceschanged = function() {
            voices = synth.getVoices();
            setVoiceAndSpeak();
        };
    } else {
        setVoiceAndSpeak();
    }
    
    function setVoiceAndSpeak() {
        // Filtrar voces en español
        const spanishVoices = voices.filter(voice => voice.lang.includes('es'));
        
        // Intentar encontrar voces de Google primero, luego cualquier voz española
        const preferredVoice = spanishVoices.find(voice => voice.name.includes('Google')) || 
                              spanishVoices[0] || 
                              voices[0]; // Última opción: cualquier voz
        
        if (preferredVoice) {
            utterance.voice = preferredVoice;
            console.log(`Usando voz: ${preferredVoice.name} (${preferredVoice.lang})`);
        } else {
            console.warn("No se encontraron voces adecuadas para español");
        }
        
        // Cancelar cualquier síntesis anterior y hablar
        synth.cancel();
        synth.speak(utterance);
    }
}

function updateStatus() {
    if (game.isCheckmate()) {
        statusElement.innerText = `¡Jaque mate! Ganó ${game.turn() === "w" ? "negras" : "blancas"} 🎉`;
        setTimeout(() => {
            announceState({ color: game.turn() === "w" ? "b" : "w", san: "hizo Jaque mate" });
        }, 5000);
        
    } else if (game.isCheck()) {
        statusElement.innerText = `¡Jaque! Turno de ${game.turn() === "w" ? "blancas" : "negras"}`;
        setTimeout(() => {
            announceState({ color: game.turn() === "w" ? "b" : "w", san: "hizo Jaque" });
        }, 5000);
        
    } else if (game.isDraw()) {
        statusElement.innerText = "¡Tablas! El juego ha terminado 🤝";
    } else {
        statusElement.innerText = `Turno de ${game.turn() === "w" ? "blancas" : "negras"}`;
    }
}

function updateMoveList() {
    movesList.innerHTML = "";

    const history = game.history({ verbose: true });
    let currentMove = "";
    
    history.forEach((move, index) => {
        if (index % 2 === 0) {
            currentMove = `${Math.floor(index / 2) + 1}. ${move.san}`;
        } else {
            currentMove += ` ${move.san}`;
            const li = document.createElement("li");
            li.innerText = currentMove;
            movesList.appendChild(li);
        }
    });

    if (history.length % 2 === 1) {
        const li = document.createElement("li");
        li.innerText = currentMove;
        movesList.appendChild(li);
    }
}

function updateMoveMessages(move) {
    const player = move.color === "w" ? "Jugador 1" : "Jugador 2";
    const message = `${player} hizo el movimiento ${move.san}`;
    
    const p = document.createElement("p");
    p.innerText = message;
    moveMessages.appendChild(p);
}

function processVoiceCommand(command) {
    console.log("[DEBUG] Comando recibido:", command);
    moveMessages.innerHTML += `<p>Comando: ${command}</p>`;

    const lowerCommand = command.toLowerCase();
    const parts = lowerCommand.split(' ');

    const normalizedParts = parts.map(part => voiceCommands[part] || part);
    const normalized = normalizedParts.join(' ');
    console.log("[DEBUG] Comando normalizado:", normalized);

    try {
        if (normalized.includes('move') || normalized.includes('to')) {
            let piece = null;
            let to = null;

            for (let i = 1; i < parts.length; i++) {
                if (voiceCommands[parts[i]] && ['r', 'n', 'b', 'q', 'k', 'p'].includes(voiceCommands[parts[i]])) {
                    piece = voiceCommands[parts[i]];
                    break;
                }
            }

            for (let i = parts.length - 1; i >= 0; i--) {
                if (/^[a-h][1-8]$/.test(parts[i])) {
                    to = parts[i];
                    break;
                }
                if (i > 0 && /^[a-h]$/.test(parts[i-1]) && /^[1-8]$/.test(parts[i])) {
                    to = parts[i-1] + parts[i];
                    break;
                }
            }

            console.log("[DEBUG] Pieza detectada:", piece, "Destino detectado:", to);

            if (!piece || !to) {
                throw new Error("No se pudo identificar la pieza o el destino");
            }

            const moves = game.moves({ verbose: true });
            const validMove = moves.find(m => m.piece === piece && m.to === to);

            if (validMove) {
                handleMove(validMove.from, validMove.to);
                announceMove(validMove);
            } else {
                throw new Error(`Movimiento inválido para ${piece} a ${to}`);
            }
        }
        else if (normalized.includes('o-o')) {
            const move = normalized.includes('o-o-o') ? 'O-O-O' : 'O-O';
            const result = game.move(move);
            if (result) {
                cg.set({
                    fen: game.fen(),
                    turnColor: game.turn() === "w" ? "white" : "black",
                    movable: {
                        color: game.turn() === "w" ? "white" : "black",
                        dests: getValidMoves()
                    }
                });
                updateStatus();
                updateMoveList();
                updateMoveMessages(result);
                announceMove({ color: result.color, san: `Enroque ${move === 'O-O' ? 'corto' : 'largo'}` });
            } else {
                throw new Error("Enroque no permitido");
            }
        }
        else if (normalized.includes('rendicion')) {    
            
            surrenderConfirm.style.display = "flex";

            updateStatus();
            updateMoveList();
            
            announceState({ color: game.turn(), san: "¿Está seguro que desea rendirse?" });
            statusElement.innerText = "El jugador ha solicitado rendirse. Por favor confirme o cancele";
        }
        else if (normalized.includes('empate')) {    

            if (!drawOfferedBy) {
                drawOfferedBy = game.turn();
            
                // Simula que el otro jugador ve la oferta
                const currentTurn = game.turn();
            
                if (drawOfferedBy !== currentTurn) {
                  drawConfirm.style.display = "flex";
                } else {
                  // Esperar al cambio de turno para mostrar al otro jugador
                  const waitForTurnChange = setInterval(() => {
                    if (game.turn() !== drawOfferedBy) {
                      clearInterval(waitForTurnChange);
                      drawConfirm.style.display = "flex";
                    }
                  }, 300);
                }
            }

            updateStatus();
            updateMoveList();
            announceState({ color: game.turn(), san: "ha propuesto tablas" });
            statusElement.innerText = "El jugador ha solicitado tablas. Por favor confirme o cancele";
        } 
        
        else if (normalized.includes('undo')) {
            const undone = game.undo();
            if (undone) {
                cg.set({
                    fen: game.fen(),
                    turnColor: game.turn() === "w" ? "white" : "black",
                    movable: {
                        color: game.turn() === "w" ? "white" : "black",
                        dests: getValidMoves()
                    }
                });
                
                announceState({ color: undone.color, san: `Movimiento deshecho: ${undone.san}` });
            } else {
                throw new Error("No hay movimientos para deshacer");
            }
        }
        else if (normalized.includes('read')) {
            const history = game.history();
            const movesText = history.length ? history.join(', ') : 'No hay movimientos';
            const turno = game.turn() === 'w' ? 'w' : 'b';
            announceState({ color: turno, san: `estos son los movimientos realizados: ${movesText}` });
        }
        else {
            throw new Error("Comando no reconocido");
        }
    } catch (error) {
        console.error("[ERROR] Error en comando:", error.message);
        moveMessages.innerHTML += `<p style="color: red;">Error: ${error.message}</p>`;
        announceMove({ color: "w", san: `Error: ${error.message}` });
    }
}

document.addEventListener('DOMContentLoaded', () => {
    announceMove({ color: "w", san: "Bienvenido a ChessTalk. Las blancas comienzan" });
    if (SpeechRecognition) {
        voiceButton.style.display = 'block';
    } else {
        moveMessages.innerHTML += `<p style="color: red;">Tu navegador no soporta reconocimiento de voz</p>`;
        announceMove({ color: "w", san: "Navegador no soporta reconocimiento de voz" });
    }
});

document.addEventListener('keydown', (event) => {
    if (event.key === 'v' || event.key === 'V') {
        if (isListening) {
            recognition.stop();
            isListening = false;
            voiceButton.textContent = 'Activar Voz';
        } else {
            recognition.start();
            isListening = true;
            voiceButton.textContent = 'Escuchando...';
        }
    }
});

console.log("[DEBUG] Juego de ajedrez iniciado:", game.fen());
initSpeechSynthesis();


document.addEventListener("DOMContentLoaded", () => {
    const startButton = document.getElementById("startButton");
    const startScreen = document.getElementById("start-screen");
    const container = document.getElementById("container");
    const status = document.getElementById("status");
  
    startButton.addEventListener("click", () => {
      startScreen.style.display = "none";
      container.style.display = "flex";
  
      resetGame();
  
      // Inicia la partida
      status.textContent = "Tu turno";
      document.getElementById("voiceButton").disabled = false;
  
      // Simula cambio de turno (ejemplo simple)
      setTimeout(() => {
        status.textContent = "Turno del rival";
      }, 4000);
    });
  });
  
  const startScreen = document.getElementById("start-screen");
  const container = document.getElementById("container");
  
  // Botón de rendirse y su modal
const surrenderButton = document.getElementById("surrenderButton");
const surrenderConfirm = document.getElementById("surrenderConfirm");
const confirmSurrender = document.getElementById("confirmSurrender");
const cancelSurrender = document.getElementById("cancelSurrender");

surrenderButton.addEventListener("click", () => {
  surrenderConfirm.style.display = "flex";
  announceState({ color: game.turn(), san: "¿Está seguro que desea rendirse?" });
  statusElement.innerText = "El jugador ha solicitado rendirse. Por favor confirme o cancele";
});

confirmSurrender.addEventListener("click", () => {
  surrenderConfirm.style.display = "none";
  announceState({ color: game.turn(), san: "se rindió" });
  statusElement.innerText = "El jugador se ha rendido 🏳️";
  cg.set({ movable: { color: null, dests: new Map() } }); // Bloquear tablero
});

cancelSurrender.addEventListener("click", () => {
  surrenderConfirm.style.display = "none";
});

// Botón de salir al menú principal y su modal
const exitButton = document.getElementById("exitButton");
const exitConfirm = document.getElementById("exitConfirm");
const confirmExit = document.getElementById("confirmExit");
const cancelExit = document.getElementById("cancelExit");

exitButton.addEventListener("click", () => {
  exitConfirm.style.display = "flex";
});

confirmExit.addEventListener("click", () => {
  exitConfirm.style.display = "none";
  container.style.display = "none";
  startScreen.style.display = "flex";
  statusElement.innerText = "Has salido de la partida";
  cg.set({ movable: { color: null, dests: new Map() } }); // Bloquear tablero
});

cancelExit.addEventListener("click", () => {
  exitConfirm.style.display = "none";
});

  
  // Botón de solicitar tablas y su modal
  const drawButton = document.getElementById("drawButton");
  const drawConfirm = document.getElementById("drawConfirm");
  const acceptDraw = document.getElementById("acceptDraw");
  const rejectDraw = document.getElementById("rejectDraw");
  
  let drawOfferedBy = null;
  
  drawButton.addEventListener("click", () => {
    if (!drawOfferedBy) {
      drawOfferedBy = game.turn();
  
      // Simula que el otro jugador ve la oferta
      const currentTurn = game.turn();
  
      if (drawOfferedBy !== currentTurn) {
        drawConfirm.style.display = "flex";
      } else {
        // Esperar al cambio de turno para mostrar al otro jugador
        const waitForTurnChange = setInterval(() => {
          if (game.turn() !== drawOfferedBy) {
            clearInterval(waitForTurnChange);
            drawConfirm.style.display = "flex";
          }
        }, 300);
      }
    }
    announceState({ color: game.turn(), san: "ha propuesto tablas" });
    statusElement.innerText = "El jugador ha solicitado tablas. Por favor confirme o cancele";
  });
  
  acceptDraw.addEventListener("click", () => {
    drawConfirm.style.display = "none";
    statusElement.innerText = "¡Tablas acordadas! 🤝";
    announceState({ color: game.turn(), san: "aceptó tablas" });
    drawOfferedBy = null;
    cg.set({ movable: { color: null, dests: new Map() } }); // Bloquear tablero
  });
  
  rejectDraw.addEventListener("click", () => {
    drawConfirm.style.display = "none";
    //alert("Has rechazado las tablas. Continúa la partida.");
    drawOfferedBy = null;
  });
  
  function resetGame() {
    game.reset(); // Resetea la lógica del ajedrez (Chess.js)
    cg.set({
      // Reinicia el tablero visualmente
      fen: game.fen(),
      turnColor: "white",
      movable: {
        color: "white",
        dests: getValidMoves()
      },
      highlight: {
        lastMove: true,
        check: true
      }
    });
  
    statusElement.innerText = "Turno de blancas";
    movesList.innerHTML = "";
    moveMessages.innerHTML = "";
  }
