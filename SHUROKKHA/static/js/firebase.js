// firebase.js
import { initializeApp } from "firebase/app";
import { getFirestore } from "firebase/firestore";

const firebaseConfig = {
  apiKey: "AIzaSyBOBkaOREVpmD8KaaqUtFiWynwwD_8KVXg",
  authDomain: "shurokka-new.firebaseapp.com",
  projectId: "shurokka-new",
  storageBucket: "shurokka-new.firebasestorage.app",
  messagingSenderId: "989370344793",
  appId: "1:989370344793:web:31ed648be0d225ce921848",
  measurementId: "G-FT5FBK3CP5"
};

const app = initializeApp(firebaseConfig);
const db = getFirestore(app);

export { db };
