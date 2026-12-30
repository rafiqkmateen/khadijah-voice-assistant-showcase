// The part of her ear that runs on the browser's sound thread, loaded by mic-ear.js: it gathers the microphone's small blocks into
// pieces and hands each one over. It judges nothing, keeps nothing and puts out silence. Its own global scope, not part of the page.
//
// Messages out: { samples, at }  samples: a Float32Array of processorOptions.piece samples, moved and not copied
//                                at: Date.now() when the first of them was heard

class MicEar extends AudioWorkletProcessor {
    constructor(options) {
        super();
        this.size = options.processorOptions.piece;
        this.begin();
    }

    begin() {
        this.piece = new Float32Array(this.size);
        this.filled = 0;
    }

    process(inputs) {
        const block = inputs[0] && inputs[0][0];
        if (!block) return true; // no microphone connected at this moment
        for (let from = 0; from < block.length;) {
            if (this.filled === 0) this.at = Date.now();
            const part = block.subarray(from, from + this.size - this.filled);
            this.piece.set(part, this.filled);
            this.filled += part.length;
            from += part.length;
            if (this.filled === this.size) {
                this.port.postMessage({ samples: this.piece, at: this.at }, [this.piece.buffer]);
                this.begin();
            }
        }
        return true;
    }
}

registerProcessor('mic-ear', MicEar);
